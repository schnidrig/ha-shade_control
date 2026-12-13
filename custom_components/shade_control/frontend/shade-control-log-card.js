/**
 * The log card: what happened to a blind or awning, one line per event.
 *
 *   type: custom:shade-control-log-card
 *   blind: cover.living_room   # the blind's paced cover
 *   hours: 24                  # optional, how far back today
 *
 * From the history of the target sensor (target changes with their row
 * and reason, commands sent), the override sensor (each hand move from
 * its last_move attribute: who, from where to where and what it led to;
 * the override's end), the mode and the cover (where it stopped, unless
 * a hand move's line says it). Newest first, about 10 lines high, then it
 * scrolls; a click on a line opens Home Assistant's dialog of its entity.
 *
 * ‹ day › in the head shows an earlier day instead (the whole day); the
 * timeline card of the same blind follows (dayShown in the shared part).
 */

const VERSION = new URL(import.meta.url).search;
const {
  DAY_NAV_STYLE,
  dayNav,
  dayOf,
  dayShown,
  describeMove,
  escape,
  findBlind,
  fire,
  formatTime,
  handleDayNav,
  nextDay,
  onDayChange,
  startOfDay,
  texts,
  translate,
  translateCommand,
  translateReason,
} = await import(`./shade-control-common.js${VERSION}`);

const CARD = "shade-control-log-card";
// Reload at most this often while the blind's entities change
const DEBOUNCE = 3000;
// A command sent this soon after a target change is on its line
const SAME_EVENT = 60 * 1000;
// Most lines shown
const MAX_LINES = 60;
// A hand move's own changes (override on, where it stopped) come this
// close to its start and end
const MOVE_SLACK = 3000;
// A hand move is judged this long after the cover stopped (the override
// starts then)
const MOVE_QUIET = 5000;
const MOVING = new Set(["opening", "closing"]);

const STYLE = `
  ha-card { padding: 16px 18px; display: flex; flex-direction: column; gap: 4px; }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 4px 12px; margin: -4px -8px 2px 0; }
  h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  .days button.day { font-size: 14px; font-weight: 500; }
${DAY_NAV_STYLE}
  .line { display: flex; gap: 12px; align-items: flex-start; padding: 6px 8px; margin: 0 -8px;
    border-radius: 8px; cursor: pointer; font-size: 13px; color: var(--primary-text-color); }
  .line:hover { background: color-mix(in srgb, var(--primary-text-color) 6%, transparent); }
  .time { flex: none; width: 5.5em; color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  ha-icon { flex: none; --mdc-icon-size: 18px; color: var(--secondary-text-color); }
  .text { flex: 1 1 0; min-width: 0; }
  .more { display: block; font-size: 12px; color: var(--secondary-text-color); }
  .empty { font-size: 13px; color: var(--secondary-text-color); }
  /* About 10 lines, then it scrolls */
  .lines { max-height: 400px; overflow-y: auto; padding: 0 8px; margin: 0 -8px;
    scrollbar-width: thin; }
`;

const ICONS = {
  target: "mdi:bullseye-arrow",
  sent: "mdi:send",
  override: "mdi:hand-back-right",
  overrideEnd: "mdi:hand-back-right-off",
  mode: "mdi:form-select",
  cover: "mdi:window-shutter",
  awning: "mdi:awning-outline",
};

/** A history entry's time in ms: its update (a state or an attribute change). */
const changed = (entry) => entry.lu * 1000;

class ShadeControlLogCard extends HTMLElement {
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
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._blind === undefined && !this._finding) this._find();
    else if (this._blind) this._watch();
  }

  getCardSize() {
    return 6;
  }

  connectedCallback() {
    if (this._blind && this._hass) this._load();
    this._offDay = onDayChange((key) => {
      if (key === this._config?.blind) this._load();
    });
  }

  disconnectedCallback() {
    clearTimeout(this._timer);
    this._timer = null;
    this._offDay?.();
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
    if (this._blind) this._load();
    else this._render();
  }

  _entities() {
    const b = this._blind;
    return b ? [b.target, b.override, b.mode, b.cover].filter(Boolean) : [];
  }

  /** Reload shortly after one of the blind's entities changed. */
  _watch() {
    const states = this._entities().map((e) => this._hass.states[e]);
    const language = this._hass.language;
    const same =
      this._seen &&
      this._seen.language === language &&
      this._seen.states.every((s, i) => s === states[i]);
    if (same) return;
    const languageOnly = this._seen && this._seen.states.every((s, i) => s === states[i]);
    this._seen = { language, states };
    if (languageOnly) {
      this._render();
      return;
    }
    // An earlier day doesn't change
    if (this._data?.today === false) return;
    clearTimeout(this._timer);
    this._timer = setTimeout(() => this._load(), DEBOUNCE);
  }

  _hours() {
    const hours = Number(this._config.hours ?? 24);
    return Number.isFinite(hours) && hours > 0 ? Math.min(hours, 24 * 7) : 24;
  }

  async _load() {
    clearTimeout(this._timer);
    this._timer = null;
    const hass = this._hass;
    if (!hass || !this._blind) return;
    const now = Date.now();
    // Today: the last hours; an earlier day: all of it
    const day = dayShown(hass, this._config.blind);
    const today = day === startOfDay(hass).getTime();
    const start = today ? now - this._hours() * 3600 * 1000 : day;
    const end = today ? now : nextDay(hass, day);
    try {
      const history = await hass.callWS({
        type: "history/history_during_period",
        start_time: new Date(start).toISOString(),
        end_time: new Date(end).toISOString(),
        entity_ids: this._entities(),
        minimal_response: false,
        no_attributes: false,
        significant_changes_only: false,
      });
      this._data = { day, today, start, end, history };
    } catch (err) {
      console.error(`${CARD}: loading the history failed`, err);
      this._data = { day, today, start, end, history: {} };
    }
    this._seen = { language: hass.language, states: this._entities().map((e) => hass.states[e]) };
    this._render();
  }

  /** The events, newest first: { at, entity, icon, text, more }. */
  _events(t) {
    const hass = this._hass;
    const b = this._blind;
    const { start, end, history } = this._data;
    const events = [];
    const add = (at, entity, icon, text, more = "") => {
      if (at >= start && at < end) events.push({ at, entity, icon, text, more });
    };
    const format = (entity, state) => {
      const stateObj = hass.states[entity];
      return stateObj ? hass.formatEntityState(stateObj, state) : state;
    };
    const time = (iso) => {
      const date = iso ? new Date(iso) : null;
      return date && !Number.isNaN(date.getTime()) ? formatTime(hass, date) : "";
    };

    // The target: its changes (with row and reason) and the commands sent.
    // States without a row (while Home Assistant starts) are left out, and
    // a change is against the last target shown: a restart leaves no line.
    let previous = null;
    let decided = null;
    for (const entry of history[b.target] ?? []) {
      const a = entry.a ?? {};
      if (a.rule && !["unavailable", "unknown"].includes(entry.s)) {
        if (decided && (entry.s !== decided.s || a.rule !== decided.rule)) {
          const reason = a.reason ? translateReason(a.reason, t) : "";
          add(changed(entry), b.target, ICONS.target, t.card.log.target(format(b.target, entry.s), translate(a.rule, t)), reason);
        }
        decided = { s: entry.s, rule: a.rule };
      }
      const sentAt = a.last_command_at ? new Date(a.last_command_at).getTime() : NaN;
      if (a.last_command && !Number.isNaN(sentAt) && a.last_command_at !== previous?.a?.last_command_at) {
        const sent = t.card.log.sent(translateCommand(a.last_command, t));
        // The last target change before it was sent (its attribute may
        // only come with the next update)
        const target = events.findLast(
          (e) => e.icon === ICONS.target && e.at <= sentAt + 1000 && sentAt - e.at < SAME_EVENT
        );
        if (target && !target.sent) {
          target.sent = true;
          target.more = target.more ? `${target.more} · ${sent}` : sent;
        } else add(sentAt, b.target, ICONS.sent, sent);
      }
      previous = entry;
    }

    // Hand moves (the override sensor's last_move: from where to where,
    // and what it led to) and the override on (cause, until) and off. An
    // override that a move started is on the move's line.
    const moves = [];
    const starts = [];
    previous = null;
    for (const entry of history[b.override] ?? []) {
      const a = entry.a ?? {};
      const move = a.last_move;
      if (move?.start && !moves.some((m) => m.move.start === move.start)) {
        const startAt = new Date(move.start).getTime();
        const endAt = new Date(move.end ?? move.start).getTime();
        if (!Number.isNaN(startAt)) moves.push({ move, startAt, endAt: Number.isNaN(endAt) ? startAt : endAt });
      }
      if (previous && entry.s !== previous.s) {
        if (entry.s === "on") starts.push({ at: changed(entry), a });
        else if (entry.s === "off") add(changed(entry), b.override, ICONS.overrideEnd, t.card.log.overrideEnd);
      }
      previous = entry;
    }
    const during = (at, m) => at >= m.startAt - MOVE_SLACK && at <= m.endAt + MOVE_QUIET + MOVE_SLACK;
    for (const { at, a } of starts) {
      const until = a.until === "target_change" ? t.card.log.nextTarget : time(a.until);
      const move = moves.find((m) => m.move.outcome === "override_started" && during(at, m));
      if (move) move.until = until;
      else {
        const cause = t.card.log.causes[a.cause] ?? a.cause ?? "";
        add(at, b.override, ICONS.override, t.card.log.override(cause, until));
      }
    }
    for (const m of moves) {
      const { text, outcome } = describeMove(m.move, t, {
        awning: b.awning,
        cover: b.cover,
        hass,
        until: m.until ?? "",
      });
      add(m.startAt, b.override, ICONS.override, text, outcome);
    }

    // The mode
    previous = null;
    for (const entry of history[b.mode] ?? []) {
      if (previous && entry.s !== previous.s && !["unavailable", "unknown"].includes(entry.s)) {
        add(changed(entry), b.mode, ICONS.mode, t.card.log.mode(format(b.mode, entry.s)));
      }
      previous = entry;
    }

    // The cover where it stopped (not while moving), with its position;
    // not where a hand move stopped (that move's line says it)
    let shown = null;
    for (const entry of history[b.cover] ?? []) {
      if (MOVING.has(entry.s) || ["unavailable", "unknown"].includes(entry.s)) continue;
      const position = entry.a?.current_position;
      const key = `${entry.s}/${position}`;
      if (shown === null) {
        shown = key;
        continue;
      }
      if (key === shown) continue;
      shown = key;
      if (moves.some((m) => during(changed(entry), m))) continue;
      const state = format(b.cover, entry.s);
      const text = position != null && position !== 0 && position !== 100 ? `${state}, ${position} %` : state;
      add(changed(entry), b.cover, b.awning ? ICONS.awning : ICONS.cover, t.card.log.cover(text, b.awning));
    }

    return events.sort((x, y) => y.at - x.at).slice(0, MAX_LINES);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      handleDayNav(this.shadowRoot, () => this._hass, () => this._config.blind);
      this.shadowRoot.addEventListener("keydown", (ev) => {
        if ((ev.key === "Enter" || ev.key === " ") && ev.target.closest?.(".line")) {
          ev.preventDefault();
          this._click(ev);
        }
      });
    }
    const hass = this._hass;
    const t = texts(hass);
    const parts = [];
    const title = this._config.title === false ? "" : `<h2>${escape(this._config.title || t.logbook)}</h2>`;
    const day = this._data?.day ?? startOfDay(hass).getTime();
    parts.push(`<div class="head">${title}${dayNav(hass, t, day)}</div>`);
    if (this._blind === null || (this._blind && !this._blind.target)) {
      parts.push(`<div class="empty">${escape(t.card.notABlind)}</div>`);
    } else if (this._data) {
      const events = this._events(t);
      const today = dayOf(hass, new Date());
      const yesterday = dayOf(hass, new Date(Date.now() - 24 * 3600 * 1000));
      // The day only for lines before today in today's view
      const prefix = (date) => {
        const key = dayOf(hass, date);
        if (key === today || !this._data.today) return "";
        if (key === yesterday) return `${t.card.log.yesterday} `;
        return `${new Intl.DateTimeFormat(hass.locale?.language || "en", { day: "numeric", month: "numeric" }).format(date)} `;
      };
      const lines = [];
      for (const e of events) {
        const date = new Date(e.at);
        lines.push(`<div class="line" data-entity="${escape(e.entity)}" role="button" tabindex="0">
          <span class="time">${escape(prefix(date) + formatTime(hass, date))}</span>
          <ha-icon icon="${e.icon}"></ha-icon>
          <span class="text">${escape(e.text)}${e.more ? `<span class="more">${escape(e.more)}</span>` : ""}</span>
        </div>`);
      }
      if (lines.length) parts.push(`<div class="lines">${lines.join("")}</div>`);
      if (!events.length) {
        const empty = this._data.today ? t.card.log.empty(this._hours()) : t.card.log.emptyDay;
        parts.push(`<div class="empty">${escape(empty)}</div>`);
      }
    }
    // Keep the scroll position, unless another day is shown
    const sameDay = this._shownDay === this._data?.day;
    this._shownDay = this._data?.day;
    const scrolled = sameDay ? (this.shadowRoot.querySelector(".lines")?.scrollTop ?? 0) : 0;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${parts.join("")}</ha-card>`;
    const box = this.shadowRoot.querySelector(".lines");
    if (box) box.scrollTop = scrolled;
  }

  _click(ev) {
    const line = ev.target.closest?.(".line");
    if (line?.dataset.entity) fire(this, "hass-more-info", { entityId: line.dataset.entity });
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlLogCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.logPickerName,
    description: t.card.logPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
