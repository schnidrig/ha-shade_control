/**
 * The blind card: one blind or awning of shade_control in one card.
 *
 *   type: custom:shade-control-blind-card
 *   blind: cover.living_room      # the blind's paced cover
 *   name: Living room             # optional: instead of the device's name
 *   navigation_path: /x/decisions-living-room  # optional: where the name
 *                                 # leads; else it opens the target's dialog
 *
 * It shows the name and the target (a coloured chip, dashed while the
 * master switch only simulates), the row that set it, the sun at the
 * window and, for a sun_exposure window, the view out of it (tap: larger;
 * on a phone, a screen narrower than 600 px, folded away behind a row
 * that unfolds it: by the screen, not the card's width, so all cards on a
 * page do the same) and below it a bar of today (where the sun shone in,
 * where clouds kept it out, and the clear-sky sun still ahead, with a line
 * for now: as on sun_exposure's window card), a drawing of the blind with open, stop and close, the slats
 * (where the cover tilts), the mode as buttons, the manual override after a move by
 * hand (with End) and any errors. An awning reaches out instead, with
 * extend, stop and retract, and offers the modes by hand, in, out and auto.
 * An awning with a valance cover has a row for the valance below: its
 * drop, with up, stop and down, and a tap for its own more-info.
 * A blind behind an awning has the toggle Ignore the awning below its modes.
 *
 * It finds the blind's other entities itself, from its device, as the
 * dashboard strategy does (shade-control-common.js). Every command goes to
 * the paced cover, so it is queued and counts as a move by hand.
 *
 * The bar's clear-sky sun comes from the Clear-sky sun's periods_today, the
 * sunshine so far from the recorder's history of the window's Sunshine.
 * An awning that follows a sun_exposure awning shows no window's view, and
 * its line and bar take the clear-sky sun on any of its windows and areas
 * together, the sunshine from its own sun sensor.
 */

const VERSION = new URL(import.meta.url).search;
const {
  AWNING_MODES,
  DOMAIN,
  SET_TILT_POSITION,
  TILT,
  dayOf,
  daylightToday,
  describeMove,
  escape,
  patch,
  findBlind,
  fire,
  formatTime,
  mergedPeriods,
  periods,
  startOfDay,
  targetColour,
  texts,
  translate,
} = await import(`./shade-control-common.js${VERSION}`);

const CARD = "shade-control-blind-card";
// On a screen this narrow (a phone), the view folds away
const PHONE = "(max-width: 600px)";
const SUN = "#f59e0b";
// How often the bar's now line moves on
const TICK = 60 * 1000;
// How often the sunshine so far is loaded again, at the latest; and at
// most, when Sunshine changes
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;

function navigate(path) {
  history.pushState(null, "", path);
  fire(window, "location-changed", { replace: false });
}

/** A date from a sensor's state, or null. */
function dateOf(state) {
  const value = state?.state;
  if (!value || value === "unknown" || value === "unavailable") return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** The time, with "tomorrow" or the weekday in front if it isn't today. */
function when(hass, date, t) {
  const time = formatTime(hass, date);
  const today = new Date();
  if (dayOf(hass, date) === dayOf(hass, today)) return time;
  const tomorrow = new Date(today.getTime() + 24 * 3600 * 1000);
  if (dayOf(hass, date) === dayOf(hass, tomorrow)) return `${t.card.tomorrow} ${time}`;
  const weekday = new Intl.DateTimeFormat(hass.locale?.language || "en", {
    weekday: "short",
  }).format(date);
  return `${weekday} ${time}`;
}

const STYLE = `
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  ha-card.simulated { border-style: dashed; }
  .head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 6px 8px; }
  .name { display: flex; align-items: center; gap: 8px; padding: 0; border: none;
    min-width: 0; white-space: nowrap;
    background: none; font: inherit; font-size: 16px; font-weight: 600;
    color: var(--primary-text-color); text-align: left; cursor: pointer; }
  .name ha-icon { --mdc-icon-size: 20px; flex: none; color: var(--secondary-text-color); }
  .name .text { overflow: hidden; text-overflow: ellipsis; }
  .name .more { color: var(--secondary-text-color); font-weight: 400; }
  .chip { padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600;
    border: 1px solid transparent; white-space: nowrap; margin-left: auto; }
  .chip.simulated { border-style: dashed; }
  .rule { font-size: 12px; color: var(--secondary-text-color); margin-top: -6px; }
  .sun { display: flex; align-items: center; gap: 8px; font-size: 13px;
    color: var(--secondary-text-color); }
  .sun ha-icon { --mdc-icon-size: 18px; }
  .sun.on ha-icon { color: #d97706; }
  .sunbar { height: 18px; position: relative; border-radius: 5px; overflow: hidden;
    background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .seg { position: absolute; top: 0; bottom: 0; }
  .seg.shone { background: ${SUN}; }
  .seg.clouds { background: color-mix(in srgb, ${SUN} 35%, var(--card-background-color, #fff)); }
  .seg.ahead { background: repeating-linear-gradient(135deg,
    color-mix(in srgb, ${SUN} 55%, var(--card-background-color, #fff)) 0 5px,
    color-mix(in srgb, ${SUN} 22%, var(--card-background-color, #fff)) 5px 8px); }
  .now { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); }
  .picture { position: relative; display: block; width: 100%; padding: 0; border: none;
    border-radius: 10px; overflow: hidden; cursor: pointer;
    background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent); }
  .picture img { display: block; width: 100%; height: auto; }
  .picture .enlarge { position: absolute; right: 6px; bottom: 6px; display: flex; padding: 3px;
    border-radius: 6px; background: rgba(255, 255, 255, 0.9); color: #1f2328; }
  .picture .enlarge ha-icon { --mdc-icon-size: 16px; }
  .unfold { display: flex; align-items: center; gap: 8px; width: 100%; padding: 8px 10px;
    border: 1px solid var(--divider-color); border-radius: 8px; background: none; font: inherit;
    font-size: 13px; color: var(--primary-text-color); cursor: pointer; text-align: left; }
  .unfold ha-icon { --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .unfold .more { margin-left: auto; color: var(--secondary-text-color); }
  .row { display: flex; align-items: center; gap: 8px; }
  .drawing { flex: 1 1 0; height: 34px; border-radius: 6px; position: relative;
    overflow: hidden; cursor: pointer; border: none; padding: 0;
    background: color-mix(in srgb, #60a5fa 22%, var(--card-background-color, #fff)); }
  .drawing .hang { position: absolute; left: 0; right: 0; top: 0;
    background: repeating-linear-gradient(180deg, #7c6a4a 0 3px, #9c8762 3px 6px); }
  .drawing.awning { background: color-mix(in srgb, var(--secondary-text-color) 12%, transparent); }
  .drawing .wall { position: absolute; left: 0; top: 0; bottom: 0; width: 8px;
    background: var(--secondary-text-color); opacity: 0.6; }
  .drawing .reach { position: absolute; left: 8px; top: 5px; bottom: 5px;
    border-radius: 0 4px 4px 0;
    background: repeating-linear-gradient(90deg, #c2410c 0 14px, #f3e8d8 14px 28px); }
  .drawing .label { position: absolute; right: 8px; top: 8px; font-size: 12px; font-weight: 600;
    color: #1f2328; background: rgba(255, 255, 255, 0.85); padding: 1px 6px; border-radius: 4px; }
  button.icon { width: 38px; height: 36px; flex: none; border-radius: 8px;
    border: 1px solid var(--divider-color); background: var(--card-background-color, #fff);
    color: var(--primary-text-color); cursor: pointer; display: flex;
    align-items: center; justify-content: center; padding: 0; }
  button.icon ha-icon { --mdc-icon-size: 20px; }
  .buttons3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
  button.text { padding: 8px 4px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff); color: var(--primary-text-color);
    font: inherit; font-size: 13px; font-weight: 500; cursor: pointer; }
  button:active { filter: brightness(0.92); }
  .slats { display: flex; flex-direction: column; gap: 6px; padding: 10px; border-radius: 8px;
    background: color-mix(in srgb, var(--secondary-text-color) 8%, transparent); }
  .slats .what { flex: 1 1 0; font-size: 13px; color: var(--secondary-text-color); }
  .slats .what strong { color: var(--primary-text-color); }
  .slats input { width: 100%; margin: 0; accent-color: #7c6a4a; }
  .louvre { width: 24px; height: 24px; flex: none; display: flex; flex-direction: column;
    justify-content: space-around; align-items: center; }
  .louvre span { display: block; width: 18px; height: 3px; border-radius: 2px; background: #7c6a4a; }
  .modes { display: flex; flex-wrap: wrap; border: 1px solid var(--divider-color);
    border-radius: 8px; overflow: hidden; }
  .modes button { flex: 1 1 auto; padding: 8px 6px; border: none;
    border-left: 1px solid var(--divider-color); background: var(--card-background-color, #fff);
    color: var(--primary-text-color); font: inherit; font-size: 12px; cursor: pointer; }
  .modes button:first-child { border-left: none; }
  .modes button.on { background: var(--primary-text-color); color: var(--card-background-color, #fff);
    font-weight: 600; }
  .hint { font-size: 12px; color: var(--secondary-text-color); }
  .override { display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 10px; border-radius: 8px; font-size: 13px;
    background: color-mix(in srgb, #2563eb 10%, transparent); }
  .override button { padding: 6px 10px; border-radius: 6px; border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff); color: var(--primary-text-color);
    font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
`;

class ShadeControlBlindCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  /** A blind for the card picker's preview: the first one there is. */
  static getStubConfig(hass) {
    const cover = Object.values(hass.entities || {}).find(
      (e) =>
        e.platform === DOMAIN &&
        e.entity_id.startsWith("cover.") &&
        hass.devices?.[e.device_id]?.model !== "Controller"
    );
    return { blind: cover?.entity_id ?? "" };
  }

  setConfig(config) {
    if (!config?.blind) throw new Error("blind: the blind's paced cover is required");
    this._config = config;
    this._blind = undefined;
    this._seen = null;
    this._shone = null;
    this._render();
  }

  set hass(hass) {
    const sunshine = this._shoneFrom();
    const changed = this._hass && sunshine && hass.states[sunshine] !== this._hass.states[sunshine];
    this._hass = hass;
    if (this._blind === undefined && !this._finding) this._find();
    if (changed) this._loadSunshine();
    this._render();
  }

  getCardSize() {
    return 6;
  }

  connectedCallback() {
    this._tick = setInterval(() => {
      if (this._stale || Date.now() - (this._loaded ?? 0) >= REFRESH) this._loadSunshine(true);
      this._updateSunBar();
    }, TICK);
    this._phone = window.matchMedia(PHONE);
    this._onPhone = () => {
      this._narrow = this._phone.matches;
      this._seen = null;
      this._render();
    };
    this._phone.addEventListener("change", this._onPhone);
    this._onPhone();
  }

  disconnectedCallback() {
    clearInterval(this._tick);
    this._phone?.removeEventListener("change", this._onPhone);
  }

  async _find() {
    this._finding = true;
    try {
      this._blind = await findBlind(this._hass, this._config.blind);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.blind} failed`, err);
      this._blind = null;
    }
    this._finding = false;
    this._seen = null;
    this._render();
    this._loadSunshine(true);
  }

  /**
   * What says where the sun shone today: the window's Sunshine; for a
   * sun_exposure awning (several targets), its own sun sensor.
   */
  _shoneFrom() {
    const b = this._blind;
    return (b?.targets ? b.sun : b?.sunshine) || null;
  }

  /** When the sun shone in today so far: the history of the window's Sunshine. */
  async _loadSunshine(force = false) {
    const hass = this._hass;
    const b = this._blind ?? {};
    const sunshine = this._shoneFrom();
    if (!hass || !(b.clearSky || b.targets?.length) || !sunshine) return;
    const now = Date.now();
    if (!force && now - (this._loaded ?? 0) < THROTTLE) {
      // Too soon: with the next tick
      this._stale = true;
      return;
    }
    this._loaded = now;
    this._stale = false;
    const day = startOfDay(hass);
    let shone = null;
    try {
      const history = await hass.callWS({
        type: "history/history_during_period",
        start_time: day.toISOString(),
        end_time: new Date(now).toISOString(),
        entity_ids: [sunshine],
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      });
      // The last state goes on until the next load (the bar ends it at now)
      const on = periods(history?.[sunshine], day.getTime(), Infinity).filter((p) => p.state === "on");
      shone = { day: day.getTime(), on };
    } catch (err) {
      console.error(`${CARD}: loading the history of ${sunshine} failed`, err);
    }
    // Another blind was picked meanwhile
    if (this._shoneFrom() !== sunshine) return;
    this._shone = shone;
    this._updateSunBar();
  }

  /** The bar alone, so the rest of the card (buttons, slider, view) stays. */
  _updateSunBar() {
    const bar = this.shadowRoot?.querySelector(".sunbar");
    if (bar) bar.outerHTML = this._sunBar(texts(this._hass));
  }

  /** The states this card shows: it renders again only when one changes. */
  _states() {
    const b = this._blind;
    if (!b) return [];
    return [
      b.cover, b.valance, b.target, b.mode, b.ignoreAwning, b.override, b.sun, b.clearSky, b.sunshine,
      b.sunUntil, b.sunNext, b.view, ...(b.targets ?? []),
    ].map((entity) => (entity ? this._hass.states[entity] : null));
  }

  _render() {
    if (!this._config || !this._hass || this._dragging) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      this.shadowRoot.addEventListener("pointerdown", (ev) => {
        if (ev.target.matches?.("input[type=range]")) this._dragging = true;
      });
      // A drag that ends without a change: show the states again
      const release = () =>
        setTimeout(() => {
          if (!this._dragging) return;
          this._dragging = false;
          this._seen = null;
          this._render();
        }, 300);
      this.shadowRoot.addEventListener("pointerup", release);
      this.shadowRoot.addEventListener("pointercancel", release);
      this.shadowRoot.addEventListener("change", (ev) => this._change(ev));
    }
    const states = this._states();
    const language = this._hass.language;
    if (
      this._seen &&
      this._seen.language === language &&
      this._seen.blind === this._blind &&
      this._seen.narrow === this._narrow &&
      this._seen.unfolded === this._unfolded &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = {
      language,
      blind: this._blind,
      narrow: this._narrow,
      unfolded: this._unfolded,
      states,
    };
    const t = texts(this._hass);
    let body;
    if (this._blind === undefined) body = "";
    else if (!this._blind) body = `<div class="warning">${escape(t.card.notABlind)}</div>`;
    else body = this._body(t);
    const simulated = this._target()?.state?.endsWith("_simulation");
    patch(
      this.shadowRoot,
      `<style>${STYLE}</style>
      <ha-card class="${simulated ? "simulated" : ""}">${body}</ha-card>`
    );
  }

  _target() {
    return this._blind?.target ? this._hass.states[this._blind.target] : null;
  }

  _body(t) {
    const hass = this._hass;
    const b = this._blind;
    const cover = hass.states[b.cover];
    const target = this._target();
    const name = this._config.name || b.name;
    const parts = [];

    // Name and target
    let chip = "";
    if (target) {
      const simulated = target.state.endsWith("_simulation");
      const colour = targetColour(target.state, b.awning);
      chip = `<span class="chip ${simulated ? "simulated" : ""}" style="background:
        color-mix(in srgb, ${colour} 16%, transparent); color: color-mix(in srgb, ${colour}
        75%, var(--primary-text-color)); border-color: ${simulated ? colour : "transparent"}">
        ${escape(hass.formatEntityState(target))}</span>`;
    }
    parts.push(`<div class="head">
      <button class="name" data-action="name">
        <ha-icon icon="${b.awning ? "mdi:awning-outline" : "mdi:window-shutter"}"></ha-icon>
        <span class="text">${escape(name)}</span><span class="more">›</span>
      </button>${chip}</div>`);
    const rule = target?.attributes?.rule;
    if (rule) parts.push(`<div class="rule">${escape(`${t.because} ${translate(rule, t)}`)}</div>`);

    // The sun at the window
    const sun = this._sunLine(t);
    if (sun) parts.push(sun);

    // The view out of the window
    const view = this._view(t);
    if (view) parts.push(view);

    // The sun today
    const bar = this._sunBar(t);
    if (bar) parts.push(bar);

    // Position
    parts.push(b.awning ? this._awning(cover, t) : this._blindRow(cover, t));
    if (b.awning && b.valance) parts.push(this._valance(hass.states[b.valance], t));

    // Slats
    const supported = cover?.attributes?.supported_features ?? 0;
    if (!b.awning && supported & (TILT | SET_TILT_POSITION)) parts.push(this._slats(cover, target, supported, t));

    // Mode
    const mode = b.mode ? hass.states[b.mode] : null;
    if (mode) {
      const options = b.awning
        ? AWNING_MODES.filter((o) => mode.attributes.options?.includes(o))
        : mode.attributes.options || [];
      // An awning's open retracts as closed does: closed (in) stands for both
      const active = b.awning && mode.state === "open" ? "closed" : mode.state;
      parts.push(`<div class="modes" role="group">${options
        .map(
          (o) => `<button class="${o === active ? "on" : ""}" aria-pressed="${o === active}"
            data-action="mode" data-option="${escape(o)}">${escape(hass.formatEntityState(mode, o))}</button>`
        )
        .join("")}</div>`);
    }

    // A blind behind an awning: Ignore the awning, as a toggle
    const ignore = b.ignoreAwning ? hass.states[b.ignoreAwning] : null;
    if (ignore) {
      const on = ignore.state === "on";
      parts.push(`<div class="modes" role="group"><button class="${on ? "on" : ""}" aria-pressed="${on}"
        data-action="ignore-awning">${escape(t.card.ignoreAwning)}</button></div>`);
    }

    // The manual override after a move by hand
    const override = b.override ? hass.states[b.override] : null;
    if (override?.state === "on") {
      const cause = override.attributes.cause
        ? hass.formatEntityAttributeValue(override, "cause")
        : "";
      const until = dateOf({ state: override.attributes.until });
      let untilText = "";
      if (until) untilText = t.card.untilTime(when(hass, until, t));
      else if (override.attributes.until === "target_change") untilText = t.card.untilTarget;
      // The move that started it (from where to where), once it stopped
      const move = override.attributes.move;
      const text = move
        ? t.card.overrideMove(describeMove(move, t, { awning: b.awning, cover: b.cover, hass }).text, untilText)
        : t.card.overrideBy(cause, untilText);
      parts.push(`<div class="override"><span>${escape(text)}</span>
        ${b.overrideReset ? `<button data-action="end">${escape(t.card.end)}</button>` : ""}</div>`);
    }

    // Errors
    for (const error of target?.attributes?.errors || []) {
      parts.push(`<ha-alert alert-type="error">${escape(error)}</ha-alert>`);
    }
    return parts.join("");
  }

  /**
   * The sun sensor (the icon) and, if it's a sun_exposure window, until when
   * the clear-sky sun shines in or when it comes next; for a sun_exposure
   * awning, on any of the windows and areas it shades.
   */
  _sunLine(t) {
    const hass = this._hass;
    const b = this._blind;
    const sensor = b.sun ? hass.states[b.sun] : null;
    if (!sensor) return "";
    const on = sensor.state === "on";
    let text;
    if (b.targets) {
      // An awning: the clear-sky sun on any of its windows and areas
      const list = mergedPeriods(hass, b.targets, true);
      const ms = Date.now();
      const current = list.find((p) => p.from <= ms && ms < p.to);
      const coming = list.find((p) => p.from > ms);
      if (current) text = t.card.sunUntil(when(hass, new Date(current.to), t));
      else if (coming) text = t.card.sunNext(when(hass, new Date(coming.from), t));
      else text = on ? t.card.sunOn : t.card.sunOff;
    } else {
      const now = hass.states[b.clearSky || b.sunshine];
      const until = dateOf(hass.states[b.sunUntil]);
      const next = dateOf(hass.states[b.sunNext]);
      if (now?.state === "on" && until) text = t.card.sunUntil(when(hass, until, t));
      else if (now?.state !== "on" && next) text = t.card.sunNext(when(hass, next, t));
      else text = on ? t.card.sunOn : t.card.sunOff;
    }
    return `<div class="sun ${on ? "on" : ""}">
      <ha-icon icon="${on ? "mdi:white-balance-sunny" : "mdi:weather-cloudy"}"></ha-icon>
      <span>${escape(text)}</span></div>`;
  }

  /**
   * Today from sunrise to sunset, for a sun_exposure window: in each
   * clear-sky period, where the sun shone in so far (the window's Sunshine
   * on), where clouds kept it out, and the rest still ahead; a line for now.
   */
  _sunBar(t) {
    const hass = this._hass;
    const b = this._blind;
    let today;
    if (b.targets) {
      if (!b.targets.length) return "";
      today = mergedPeriods(hass, b.targets);
    } else {
      const list = b.clearSky ? hass.states[b.clearSky]?.attributes?.periods_today : null;
      if (!Array.isArray(list)) return "";
      today = list
        .map((p) => ({ from: Date.parse(p.start), to: Date.parse(p.end) }))
        .filter((p) => p.from < p.to);
    }
    const now = Date.now();
    const [from, to] = daylightToday(hass);
    const pct = (at) => ((Math.min(Math.max(at, from), to) - from) / (to - from)) * 100;
    const seg = (start, end, kind) =>
      end > start
        ? `<div class="seg ${kind}" style="left: ${pct(start)}%; width: ${pct(end) - pct(start)}%"></div>`
        : "";
    // Without a Sunshine, all that's known is the clear-sky sun
    let shone = today;
    if (this._shoneFrom()) shone = this._shone?.day === startOfDay(hass).getTime() ? this._shone.on : [];
    const parts = [];
    for (const p of today) {
      const past = Math.min(p.to, now);
      parts.push(seg(p.from, past, "clouds"));
      for (const s of shone) parts.push(seg(Math.max(s.from, p.from), Math.min(s.to, past), "shone"));
      parts.push(seg(Math.max(p.from, now), p.to, "ahead"));
    }
    if (now > from && now < to) parts.push(`<div class="now" style="left: ${pct(now)}%"></div>`);
    const time = (ms) => formatTime(hass, new Date(ms));
    const label = escape(t.card.sunDay(today.map((p) => `${time(p.from)}–${time(p.to)}`).join(", ")));
    return `<div class="sunbar" role="img" aria-label="${label}" title="${label}">${parts.join("")}</div>`;
  }

  /** The window's view: the picture, or on a phone a row that unfolds it. */
  _view(t) {
    const image = this._blind.view ? this._hass.states[this._blind.view] : null;
    const url = image?.attributes?.entity_picture;
    if (!url) return "";
    if (this._narrow && !this._unfolded) {
      return `<button class="unfold" data-action="unfold" aria-expanded="false">
        <ha-icon icon="mdi:image-outline"></ha-icon><span>${escape(t.card.showView)}</span>
        <span class="more">›</span></button>`;
    }
    // Its state (when it last changed) makes the browser fetch it again
    const src = `${url}${url.includes("?") ? "&" : "?"}state=${encodeURIComponent(image.state)}`;
    return `<button class="picture" data-action="view" aria-label="${escape(t.card.enlargeView)}"
      title="${escape(t.card.enlargeView)}">
      <img src="${escape(src)}" alt="${escape(image.attributes.friendly_name ?? "")}">
      <span class="enlarge"><ha-icon icon="mdi:arrow-expand"></ha-icon></span></button>`;
  }

  _position(cover) {
    const position = cover?.attributes?.current_position;
    if (typeof position === "number") return position;
    if (cover?.state === "open") return 100;
    if (cover?.state === "closed") return 0;
    return null;
  }

  _blindRow(cover, t) {
    const position = this._position(cover);
    const moving = ["opening", "closing"].includes(cover?.state);
    let label;
    if (moving || position === null) label = this._hass.formatEntityState(cover);
    else if (position >= 100) label = t.card.positionOpen;
    else if (position <= 0) label = t.card.positionClosed;
    else label = t.card.positionAt(position);
    const down = position === null ? 0 : 100 - position;
    return `<div class="row">
      <button class="drawing" data-action="more-info" aria-label="${escape(label)}">
        <div class="hang" style="height: ${down}%"></div>
        <span class="label">${escape(label)}</span>
      </button>
      <button class="icon" data-action="cover" data-service="open_cover" aria-label="${escape(t.open)}" title="${escape(t.open)}"><ha-icon icon="mdi:arrow-up"></ha-icon></button>
      <button class="icon" data-action="cover" data-service="stop_cover" aria-label="${escape(t.stop)}" title="${escape(t.stop)}"><ha-icon icon="mdi:stop"></ha-icon></button>
      <button class="icon" data-action="cover" data-service="close_cover" aria-label="${escape(t.close)}" title="${escape(t.close)}"><ha-icon icon="mdi:arrow-down"></ha-icon></button>
    </div>`;
  }

  /** An awning reaches out from the wall: open_cover extends it. */
  _awning(cover, t) {
    const position = this._position(cover);
    const moving = ["opening", "closing"].includes(cover?.state);
    let label;
    if (moving || position === null) label = this._hass.formatEntityState(cover);
    else if (position >= 100) label = t.card.awningOut;
    else if (position <= 0) label = t.card.awningIn;
    else label = t.card.awningAt(position);
    const reach = position ?? 0;
    return `<div class="row"><button class="drawing awning" data-action="more-info" aria-label="${escape(label)}">
        <div class="wall"></div>
        <div class="reach" style="width: calc(${reach / 100} * (100% - 8px))"></div>
        <span class="label">${escape(label)}</span>
      </button></div>
      <div class="buttons3">
        <button class="text" data-action="cover" data-service="close_cover">${escape(t.retract)}</button>
        <button class="text" data-action="cover" data-service="stop_cover">${escape(t.stop)}</button>
        <button class="text" data-action="cover" data-service="open_cover">${escape(t.extend)}</button>
      </div>`;
  }

  /**
   * A motorised valance under the awning: how far down it is, and up, stop
   * and down. Its cover counts like an awning's: 0 % up (close_cover), 100 %
   * fully down (open_cover). A tap on the drawing opens its details, with
   * the position slider.
   */
  _valance(cover, t) {
    const position = this._position(cover);
    const moving = ["opening", "closing"].includes(cover?.state);
    let label;
    if (moving || position === null) label = cover ? this._hass.formatEntityState(cover) : "–";
    else if (position >= 100) label = t.card.valanceDown;
    else if (position <= 0) label = t.card.valanceUp;
    else label = t.card.valanceAt(position);
    const down = position ?? 0;
    return `<div class="row">
      <button class="drawing" data-action="valance-info" aria-label="${escape(label)}">
        <div class="hang" style="height: ${down}%"></div>
        <span class="label">${escape(label)}</span>
      </button>
      <button class="icon" data-action="valance" data-service="close_cover" aria-label="${escape(t.card.raiseValance)}" title="${escape(t.card.raiseValance)}"><ha-icon icon="mdi:arrow-up"></ha-icon></button>
      <button class="icon" data-action="valance" data-service="stop_cover" aria-label="${escape(t.stop)}" title="${escape(t.stop)}"><ha-icon icon="mdi:stop"></ha-icon></button>
      <button class="icon" data-action="valance" data-service="open_cover" aria-label="${escape(t.card.lowerValance)}" title="${escape(t.card.lowerValance)}"><ha-icon icon="mdi:arrow-down"></ha-icon></button>
    </div>`;
  }

  _slats(cover, target, supported, t) {
    const tilt = cover?.attributes?.current_tilt_position;
    const known = typeof tilt === "number";
    // 100 % open: the slats level; 0 %: upright
    const angle = known ? 90 - tilt * 0.9 : 0;
    const louvre = `<span style="transform: rotate(${angle}deg)"></span>`.repeat(3);
    const hint = target?.attributes?.tilt_target != null ? `<span class="hint">${escape(t.card.slatsHint)}</span>` : "";
    const slider =
      supported & SET_TILT_POSITION
        ? `<input type="range" min="0" max="100" step="1" value="${known ? tilt : 0}" aria-label="${escape(t.tilt)}">`
        : "";
    return `<div class="slats">
      <div class="row">
        <span class="louvre" aria-hidden="true">${louvre}</span>
        <span class="what">${escape(t.tilt)} <strong>${known ? `${tilt} %` : "–"}</strong></span>
        <button class="icon" data-action="cover" data-service="open_cover_tilt" aria-label="${escape(t.card.openSlats)}" title="${escape(t.card.openSlats)}"><ha-icon icon="mdi:blinds-horizontal"></ha-icon></button>
        <button class="icon" data-action="cover" data-service="close_cover_tilt" aria-label="${escape(t.card.closeSlats)}" title="${escape(t.card.closeSlats)}"><ha-icon icon="mdi:blinds-horizontal-closed"></ha-icon></button>
      </div>${slider}${hint}</div>`;
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button || !this._blind) return;
    const b = this._blind;
    const hass = this._hass;
    switch (button.dataset.action) {
      case "name":
        if (this._config.navigation_path) navigate(this._config.navigation_path);
        else fire(this, "hass-more-info", { entityId: b.target || b.cover });
        break;
      case "more-info":
        fire(this, "hass-more-info", { entityId: b.cover });
        break;
      case "view":
        fire(this, "hass-more-info", { entityId: b.view });
        break;
      case "unfold":
        this._unfolded = true;
        this._seen = null;
        this._render();
        break;
      case "cover":
        hass.callService("cover", button.dataset.service, { entity_id: b.cover });
        break;
      case "valance":
        if (b.valance) hass.callService("cover", button.dataset.service, { entity_id: b.valance });
        break;
      case "valance-info":
        if (b.valance) fire(this, "hass-more-info", { entityId: b.valance });
        break;
      case "mode":
        hass.callService("select", "select_option", {
          entity_id: b.mode,
          option: button.dataset.option,
        });
        break;
      case "ignore-awning":
        hass.callService("switch", "toggle", { entity_id: b.ignoreAwning });
        break;
      case "end":
        hass.callService("button", "press", { entity_id: b.overrideReset });
        break;
    }
  }

  _change(ev) {
    if (!ev.target.matches?.("input[type=range]") || !this._blind) return;
    this._dragging = false;
    this._seen = null;
    this._hass.callService("cover", "set_cover_tilt_position", {
      entity_id: this._blind.cover,
      tilt_position: Number(ev.target.value),
    });
  }
}

/** The card's settings: the blind, and a name instead of the device's. */
class ShadeControlBlindCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) =>
        fire(this, "config-changed", { config: ev.detail.value })
      );
      this.appendChild(this._form);
    }
    const t = texts(this._hass);
    this._form.hass = this._hass;
    this._form.data = this._config;
    this._form.schema = [
      {
        name: "blind",
        required: true,
        selector: { entity: { filter: { integration: DOMAIN, domain: "cover" } } },
      },
      { name: "name", selector: { text: {} } },
    ];
    this._form.computeLabel = (schema) => t.card[schema.name] ?? schema.name;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlBlindCard);
  customElements.define(`${CARD}-editor`, ShadeControlBlindCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.pickerName,
    description: t.card.pickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
