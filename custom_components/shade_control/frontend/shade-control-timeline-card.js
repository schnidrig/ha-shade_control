/**
 * The timeline card: a day for one blind or awning, as three lanes.
 *
 *   type: custom:shade-control-timeline-card
 *   blind: cover.living_room   # the blind's paced cover
 *   start: 5                   # optional: the first hour shown (default 0)
 *   end: 22                    # optional: the last hour shown (default 24)
 *
 * Target: the target sensor's states today (coloured as in the blind
 * card). Position: the cover's position (closed 0, open 100 without one)
 * as a line, with a mark for each move by hand (the override sensor's
 * last_move); a click on a mark shows who moved it, from where to where
 * and what it led to. Sunshine: while the blind's sun sensor was on. Clear-sky sun:
 * while its sun_exposure window's clear-sky sun was on, and ahead of now
 * today's periods (the forecast: the clear-sky sensor's periods_today,
 * else the window's clear-sky calendar, which sun_exposure leaves
 * disabled), each with its times. For an awning that follows a
 * sun_exposure awning, the clear-sky sun on any of the windows and areas
 * it shades (their histories and periods_today merged). A line marks now.
 *
 * ‹ day › in the head goes back to earlier days (the date opens a date
 * picker): the whole day from the history, no forecast. The log card of
 * the same blind follows (dayShown in the shared part).
 *
 * History comes from Home Assistant's recorder; the card loads it again
 * when one of its entities changes (at most every 20 s) and every 5 minutes.
 */

const VERSION = new URL(import.meta.url).search;
const {
  DAY_NAV_STYLE,
  dayNav,
  dayShown,
  describeMove,
  escape,
  findBlind,
  formatTime,
  handleDayNav,
  mergeIntervals,
  mergedPeriods,
  nextDay,
  onDayChange,
  periods,
  startOfDay,
  targetColour,
  texts,
} = await import(
  `./shade-control-common.js${VERSION}`
);

const CARD = "shade-control-timeline-card";
const SUN = "#f59e0b";
const REFRESH = 5 * 60 * 1000;
const THROTTLE = 20 * 1000;

const STYLE = `
  ha-card { padding: 18px; display: flex; flex-direction: column; gap: 10px; }
  .head { margin: -6px 0 0 -8px; }
${DAY_NAV_STYLE}
  .lane { display: flex; align-items: center; gap: 12px; }
  .label { width: 84px; flex: none; font-size: 13px; color: var(--secondary-text-color); }
  .bar { flex: 1 1 0; height: 26px; position: relative; border-radius: 6px; overflow: hidden;
    background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent); }
  .seg { position: absolute; top: 0; bottom: 0; box-sizing: border-box; padding: 5px 4px;
    font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    color: var(--primary-text-color); }
  .seg.forecast { opacity: 0.55; background-image: repeating-linear-gradient(135deg,
    transparent 0 6px, rgba(255, 255, 255, 0.35) 6px 9px); }
  .now { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--primary-text-color); }
  .ticks { position: relative; height: 14px; margin-left: 96px; font-size: 11px;
    color: var(--secondary-text-color); }
  .ticks span { position: absolute; transform: translateX(-50%); }
  .ticks span:first-child { transform: none; }
  .ticks span:last-child { transform: translateX(-100%); }
  .note { margin: 2px 0 0; font-size: 12px; color: var(--secondary-text-color); }
  .bar.position { height: 40px; overflow: visible; }
  .bar.position svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .mark { position: absolute; top: -3px; bottom: -3px; width: 12px; margin-left: -6px; padding: 0;
    border: none; background: none; cursor: pointer; }
  .mark::after { content: ""; position: absolute; left: 5px; top: 0; bottom: 0; width: 2px;
    background: var(--warning-color, #f59e0b); }
  .mark.picked::after { width: 4px; left: 4px; }
  .picked-move { font-size: 13px; color: var(--primary-text-color); }
  .picked-move .more { display: block; font-size: 12px; color: var(--secondary-text-color); }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
`;

class ShadeControlTimelineCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("shade-control-blind-card-editor");
  }

  static getStubConfig(hass) {
    return customElements.get("shade-control-blind-card").getStubConfig(hass);
  }

  setConfig(config) {
    if (!config?.blind) throw new Error("blind: the blind's paced cover is required");
    this._config = config;
    this._blind = undefined;
    this._data = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._blind === undefined && !this._finding) this._find();
    // Load again when one of the three changes (today only)
    const watched = this._entities().map((e) => hass.states[e]);
    const today = this._data?.today !== false;
    if (today && this._watched && watched.some((s, i) => s !== this._watched[i])) this._load();
    this._watched = watched;
  }

  connectedCallback() {
    this._timer = setInterval(() => this._load(true), REFRESH);
    this._offDay = onDayChange((key) => {
      if (key === this._config?.blind) this._load(true);
    });
    // The time labels depend on the width
    this._resize = new ResizeObserver(() => {
      const width = this.clientWidth;
      if (Math.abs(width - (this._width ?? 0)) > 40) {
        this._width = width;
        this._render();
      }
    });
    this._resize.observe(this);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._resize?.disconnect();
    this._offDay?.();
  }

  getCardSize() {
    return 4;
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
    this._load(true);
  }

  _entities() {
    const b = this._blind;
    return b ? [b.target, b.sun, ...this._clearSky(), b.cover, b.override].filter(Boolean) : [];
  }

  /**
   * The Clear-sky sun sensors of the lane: the window's, or for an awning
   * that follows a sun_exposure awning, those of all its windows and areas.
   */
  _clearSky() {
    const b = this._blind;
    return b?.targets ?? (b?.clearSky ? [b.clearSky] : []);
  }

  /** The entities whose attributes the card needs (position, hand moves). */
  _withAttributes() {
    const b = this._blind;
    return b ? [b.cover, b.override].filter(Boolean) : [];
  }

  /** Today's clear-sky periods from the clear-sky sensor, if it has them. */
  _periodsToday() {
    if (this._blind?.targets) {
      return mergedPeriods(this._hass, this._blind.targets).map((p) => ({
        start: { dateTime: new Date(p.from).toISOString() },
        end: { dateTime: new Date(p.to).toISOString() },
      }));
    }
    const periods = this._hass.states[this._blind?.clearSky]?.attributes?.periods_today;
    if (!Array.isArray(periods)) return null;
    return periods.map((p) => ({ start: { dateTime: p.start }, end: { dateTime: p.end } }));
  }

  /** The history and the calendar of the day shown, then render. */
  async _load(force = false) {
    if (!this._hass || !this._blind) {
      this._render();
      return;
    }
    const now = Date.now();
    if (!force && this._loaded && now - this._loaded < THROTTLE) return;
    this._loaded = now;
    const hass = this._hass;
    const b = this._blind;
    const dayMs = dayShown(hass, this._config.blind);
    const today = dayMs === startOfDay(hass).getTime();
    const day = new Date(dayMs);
    const end = new Date(nextDay(hass, dayMs));
    try {
      const attributed = this._withAttributes();
      const period = {
        type: "history/history_during_period",
        start_time: day.toISOString(),
        end_time: new Date(today ? now : end.getTime()).toISOString(),
        significant_changes_only: false,
      };
      const [history, withAttributes, events] = await Promise.all([
        hass.callWS({
          ...period,
          entity_ids: this._entities().filter((e) => !attributed.includes(e)),
          minimal_response: true,
          no_attributes: true,
        }),
        attributed.length
          ? hass.callWS({ ...period, entity_ids: attributed, minimal_response: false, no_attributes: false })
          : Promise.resolve({}),
        b.clearSkyCalendar && !b.targets && !(today && this._periodsToday())
          ? hass
              .callApi(
                "GET",
                `calendars/${b.clearSkyCalendar}?start=${encodeURIComponent(day.toISOString())}&end=${encodeURIComponent(end.toISOString())}`
              )
              .catch(() => [])
          : Promise.resolve([]),
      ]);
      this._data = { day: dayMs, end: end.getTime(), today, now, history: { ...history, ...withAttributes }, events };
    } catch (err) {
      console.error(`${CARD}: loading the history failed`, err);
      this._data = { day: dayMs, end: end.getTime(), today, now, history: {}, events: [] };
    }
    this._render();
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      handleDayNav(this.shadowRoot, () => this._hass, () => this._config.blind);
      this.shadowRoot.addEventListener("click", (ev) => {
        const mark = ev.target.closest?.(".mark");
        if (!mark) return;
        this._picked = this._picked === mark.dataset.start ? null : mark.dataset.start;
        this._render();
      });
    }
    const t = texts(this._hass);
    let body = "";
    if (this._blind === null || (this._blind && !this._blind.target)) {
      body = `<div class="warning">${escape(t.card.notABlind)}</div>`;
    } else if (this._blind && this._data) {
      body = this._body(t);
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${body}</ha-card>`;
  }

  _body(t) {
    const hass = this._hass;
    const b = this._blind;
    const { day, end, today, now, history } = this._data;
    // Today: the sensor's periods (current), else the calendar's events
    const periodsToday = today ? this._periodsToday() : null;
    const events = periodsToday ?? this._data.events;
    const forecast = today && (periodsToday || b.clearSkyCalendar);
    const first = Math.max(0, Math.min(23, Number(this._config.start ?? 0)));
    const last = Math.max(first + 1, Math.min(24, Number(this._config.end ?? 24)));
    const from = day + first * 3600000;
    const to = last === 24 ? end : day + last * 3600000;
    const span = to - from;
    const pos = (ms) => ((Math.min(Math.max(ms, from), to) - from) / span) * 100;
    const seg = (start, end, colour, text, forecast = false) => {
      const left = pos(start);
      const width = pos(end) - left;
      if (width <= 0) return "";
      return `<div class="seg ${forecast ? "forecast" : ""}" title="${escape(text)}"
        style="left: ${left}%; width: ${width}%; background-color: color-mix(in srgb, ${colour} 45%, transparent)">
        ${width > 7 ? escape(text) : ""}</div>`;
    };
    const until = Math.min(now, to);
    const lanes = [];

    // Target
    const target = hass.states[b.target];
    const targetSegs = periods(history[b.target], from, until)
      .filter((p) => !["unknown", "unavailable"].includes(p.state))
      .map((p) =>
        seg(p.from, p.to, targetColour(p.state, b.awning), target ? hass.formatEntityState(target, p.state) : p.state)
      );
    lanes.push([t.target, targetSegs.join("")]);

    // Sunshine: while the sun sensor was on
    if (b.sun) {
      const segs = periods(history[b.sun], from, until)
        .filter((p) => p.state === "on")
        .map((p) => seg(p.from, p.to, SUN, `${formatTime(hass, new Date(p.from))}–${formatTime(hass, new Date(p.to))}`));
      lanes.push([t.sunshine, segs.join("")]);
    }

    // Clear-sky sun: so far from its history, ahead from the calendar
    const clearSky = this._clearSky();
    if (clearSky.length || (!b.targets && b.clearSkyCalendar)) {
      const segs = [];
      const time = (ms) => formatTime(hass, new Date(ms));
      // So far: while it (any of them) was on
      const shone = mergeIntervals(
        clearSky.flatMap((id) => periods(history[id], from, until).filter((p) => p.state === "on"))
      );
      for (const p of shone) segs.push(seg(p.from, p.to, SUN, `${time(p.from)}–${time(p.to)}`));
      for (const event of events ?? []) {
        const start = Date.parse(event.start?.dateTime ?? event.start?.date ?? "");
        const end = Date.parse(event.end?.dateTime ?? event.end?.date ?? "");
        if (Number.isNaN(start) || Number.isNaN(end)) continue;
        // Without the history, the calendar shows the whole day
        const ahead = clearSky.length ? Math.max(start, until) : start;
        if (end > ahead) segs.push(seg(ahead, end, SUN, `${time(start)}–${time(end)}`, ahead >= until));
      }
      lanes.push([t.clearSky, segs.join("")]);
    }

    // Position: a step line of the cover's position, marks for hand moves
    let picked = "";
    let marks = 0;
    if (b.cover) {
      const points = [];
      for (const entry of history[b.cover] ?? []) {
        if (["unknown", "unavailable"].includes(entry.s)) continue;
        let position = entry.a?.current_position;
        if (position === undefined || position === null) {
          if (entry.s === "open") position = 100;
          else if (entry.s === "closed") position = 0;
          else continue;
        }
        points.push({ at: Math.max((entry.lu ?? entry.lc ?? 0) * 1000, from), position: Number(position) });
      }
      // Open (100 %) near the top, closed (0 %) near the bottom
      const y = (position) => (6 + (100 - position) * 0.88).toFixed(1);
      let path = "";
      let left = null;
      let right = null;
      points.forEach((p, i) => {
        if (p.at > until) return;
        const x = (pos(p.at) * 10).toFixed(1);
        const next = i + 1 < points.length ? Math.min(points[i + 1].at, until) : until;
        right = (pos(next) * 10).toFixed(1);
        left ??= x;
        path += `${path ? "L" : "M"}${x},${y(p.position)} L${right},${y(p.position)} `;
      });
      const svg = path
        ? `<svg viewBox="0 0 1000 100" preserveAspectRatio="none">
            <path d="${path} L${right},100 L${left},100 Z" fill="var(--primary-color)" fill-opacity="0.15" stroke="none"/>
            <path d="${path}" fill="none" stroke="var(--primary-color)" stroke-width="2"
              vector-effect="non-scaling-stroke"/></svg>`
        : "";
      // Each hand move once (the sensor keeps the last one in every entry)
      const moves = [];
      for (const entry of history[b.override] ?? []) {
        const move = entry.a?.last_move;
        if (move?.start && !moves.some((m) => m.start === move.start)) moves.push(move);
      }
      const markHtml = [];
      for (const move of moves) {
        const at = Date.parse(move.start);
        if (Number.isNaN(at) || at < from || at > to) continue;
        const { text, outcome } = describeMove(move, t, { awning: b.awning, cover: b.cover, hass });
        const title = `${formatTime(hass, new Date(at))} ${text}${outcome ? ` · ${outcome}` : ""}`;
        const isPicked = this._picked === move.start;
        markHtml.push(`<button class="mark ${isPicked ? "picked" : ""}" data-start="${escape(move.start)}"
          title="${escape(title)}" aria-label="${escape(title)}" style="left: ${pos(at)}%"></button>`);
        if (isPicked) {
          picked = `<div class="picked-move">${escape(formatTime(hass, new Date(at)))} ${escape(text)}
            ${outcome ? `<span class="more">${escape(outcome)}</span>` : ""}</div>`;
        }
        marks += 1;
      }
      lanes.push([t.position, svg + markHtml.join(""), "position"]);
    }

    const nowLine = now >= from && now <= to ? `<div class="now" style="left: ${pos(now)}%"></div>` : "";
    const ticks = [];
    // Room for a label about every 70 px (the card's width isn't known
    // before it's shown: 4 to 8 steps)
    const width = this.shadowRoot?.host?.clientWidth || 360;
    const steps = Math.max(2, Math.min(8, Math.floor((width - 110) / 70)));
    const step = [1, 2, 3, 4, 6, 8, 12].find((h) => (last - first) / h <= steps) ?? 12;
    for (let h = first; h <= last; h += step) {
      ticks.push(`<span style="left: ${((h - first) / (last - first)) * 100}%">${escape(formatTime(hass, new Date(day + h * 3600000)))}</span>`);
    }
    return `<div class="head">${dayNav(hass, t, day)}</div>
      ${lanes
        .map(([label, segs, kind]) => `<div class="lane"><span class="label">${escape(label)}</span>
          <div class="bar ${kind ?? ""}">${segs}${nowLine}</div></div>`)
        .join("")}
      <div class="ticks">${ticks.join("")}</div>
      ${picked || (marks ? `<p class="note">${escape(t.handMoveHint)}</p>` : "")}
      ${forecast ? `<p class="note">${escape(t.card.forecast)}</p>` : ""}`;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlTimelineCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.timelinePickerName,
    description: t.card.timelinePickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
