/**
 * The status card: the house at a glance.
 *
 *   type: custom:shade-control-status-card
 *   awnings: true   # optional: protection says the awnings are in
 *
 * The master switch as a switch, wind and rain protection and the shading
 * and hot seasons as chips (coloured while on; tap: their dialog, with
 * the sensors behind them), the season select (marked with a hand while
 * set by hand; tap: its dialog, to change it), and Re-send all. While the master switch is
 * off, a banner says it's a simulation, with a button that turns it on;
 * while wind or rain protection is on, a banner says until when.
 */

const VERSION = new URL(import.meta.url).search;
const { escape, findAll, fire, formatTime, texts } = await import(
  `./shade-control-common.js${VERSION}`
);

const CARD = "shade-control-status-card";

// The chips: role, text key, icon, colour while on
const CHIPS = [
  ["wind", "wind", "mdi:weather-windy", "#7c3aed"],
  ["rain", "rain", "mdi:weather-pouring", "#7c3aed"],
  ["season", "season", "mdi:sun-thermometer", "#d97706"],
  ["hot", "hot", "mdi:thermometer-high", "#dc2626"],
];

// The season select's options that override the sensors
const SEASONS_BY_HAND = ["no_shading", "shading", "heat"];

/** **bold** in the texts as <strong>, the rest escaped. */
const bold = (text) => escape(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

const STYLE = `
  ha-card { padding: 12px 16px; display: flex; flex-direction: column; gap: 10px; }
  .banner { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px 12px; padding: 10px 14px; border-radius: 10px; font-size: 14px; line-height: 1.45; }
  .banner.simulation { background: color-mix(in srgb, #d97706 12%, transparent);
    border: 1px dashed #b45309; }
  .banner.protection { background: color-mix(in srgb, #7c3aed 12%, transparent);
    color: color-mix(in srgb, #7c3aed 60%, var(--primary-text-color)); font-weight: 500; }
  .banner button { padding: 8px 14px; border-radius: 8px; border: none; background: #b45309;
    color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
  .bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .switch { display: flex; align-items: center; gap: 8px; padding: 6px 14px 6px 8px;
    border-radius: 999px; border: 1px solid var(--divider-color); background: none;
    color: var(--primary-text-color); font: inherit; font-size: 14px; font-weight: 600; cursor: pointer; }
  .track { width: 34px; height: 20px; border-radius: 999px; position: relative;
    background: var(--disabled-color, #bdbdbd); transition: background 0.2s; }
  .track.on { background: var(--state-active-color, #2563eb); }
  .knob { position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%;
    background: #fff; transition: left 0.2s; }
  .track.on .knob { left: 16px; }
  .chip { display: flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px;
    border: 1px solid var(--divider-color); background: none; color: var(--secondary-text-color);
    font: inherit; font-size: 13px; cursor: pointer; }
  .chip ha-icon { --mdc-icon-size: 18px; }
  .chip.on { font-weight: 600; }
  .chip.by-hand { background: color-mix(in srgb, #2563eb 14%, transparent);
    border-color: color-mix(in srgb, #2563eb 40%, transparent);
    color: color-mix(in srgb, #2563eb 70%, var(--primary-text-color)); }
  .spacer { flex: 1 1 0; }
  .resend { display: flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 999px;
    border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color);
    font: inherit; font-size: 14px; font-weight: 500; cursor: pointer; }
  .resend ha-icon { --mdc-icon-size: 18px; }
  button:active { filter: brightness(0.92); }
`;

class ShadeControlStatusCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = config || {};
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._controller === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 2;
  }

  async _find() {
    this._finding = true;
    try {
      this._controller = (await findAll(this._hass)).controller;
    } catch (err) {
      console.error(`${CARD}: finding the controller failed`, err);
      this._controller = {};
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  _render() {
    if (!this._config || !this._hass || !this._controller) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    }
    const c = this._controller;
    const states = ["automation", "wind", "rain", "season", "hot", "seasonSelect", "resendAll"].map(
      (role) => (c[role] ? this._hass.states[c[role]] : null)
    );
    const language = this._hass.language;
    if (
      this._seen &&
      this._seen.language === language &&
      this._seen.states.every((s, i) => s === states[i])
    ) {
      return;
    }
    this._seen = { language, states };
    const hass = this._hass;
    const t = texts(hass);
    const parts = [];
    const automation = c.automation ? hass.states[c.automation] : null;

    if (automation?.state === "off") {
      parts.push(`<div class="banner simulation"><span>${bold(t.simulation)}</span>
        <button data-action="turn-on">${escape(t.turnOn)}</button></div>`);
    }
    for (const role of ["wind", "rain"]) {
      const state = c[role] ? hass.states[c[role]] : null;
      if (state?.state !== "on") continue;
      const awnings = this._config.awnings ? `: ${t.awningsIn}` : "";
      parts.push(`<div class="banner protection"><span>${bold(t[`${role}On`])}${escape(this._until(state, t))}${escape(awnings)}.</span></div>`);
    }

    const bar = [];
    if (automation) {
      const on = automation.state === "on";
      bar.push(`<button class="switch" role="switch" aria-checked="${on}" data-action="toggle">
        <span class="track ${on ? "on" : ""}"><span class="knob"></span></span>
        ${escape(t.automation)}: ${escape(hass.formatEntityState(automation))}</button>`);
    }
    for (const [role, key, icon, colour] of CHIPS) {
      const state = c[role] ? hass.states[c[role]] : null;
      if (!state) continue;
      const on = state.state === "on";
      const style = on
        ? `style="background: color-mix(in srgb, ${colour} 14%, transparent); border-color: color-mix(in srgb, ${colour} 40%, transparent); color: color-mix(in srgb, ${colour} 70%, var(--primary-text-color))"`
        : "";
      bar.push(`<button class="chip ${on ? "on" : ""}" ${style} data-action="more-info" data-entity="${escape(c[role])}">
        <ha-icon icon="${icon}"></ha-icon>${escape(t[key])}: ${escape(hass.formatEntityState(state))}</button>`);
    }
    const season = c.seasonSelect ? hass.states[c.seasonSelect] : null;
    if (season) {
      const byHand = SEASONS_BY_HAND.includes(season.state);
      bar.push(`<button class="chip ${byHand ? "on by-hand" : ""}" data-action="more-info" data-entity="${escape(c.seasonSelect)}">
        <ha-icon icon="${byHand ? "mdi:hand-back-right" : "mdi:sun-snowflake-variant"}"></ha-icon>${escape(t.seasonSelect)}: ${escape(hass.formatEntityState(season))}</button>`);
    }
    if (c.resendAll) {
      bar.push(`<span class="spacer"></span><button class="resend" data-action="resend">
        <ha-icon icon="mdi:send"></ha-icon>${escape(t.resendAll)}</button>`);
    }
    parts.push(`<div class="bar">${bar.join("")}</div>`);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${parts.join("")}</ha-card>`;
  }

  /** " until 12:10" from a protection sensor's until, else nothing. */
  _until(state, t) {
    const until = new Date(state.attributes?.until ?? "");
    if (Number.isNaN(until.getTime())) return "";
    return ` ${t.until} ${formatTime(this._hass, until)}`;
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    if (!button) return;
    const c = this._controller;
    const hass = this._hass;
    switch (button.dataset.action) {
      case "toggle":
        hass.callService("switch", "toggle", { entity_id: c.automation });
        break;
      case "turn-on":
        hass.callService("switch", "turn_on", { entity_id: c.automation });
        break;
      case "more-info":
        fire(this, "hass-more-info", { entityId: button.dataset.entity });
        break;
      case "resend":
        hass.callService("button", "press", { entity_id: c.resendAll });
        break;
    }
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlStatusCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.statusPickerName,
    description: t.card.statusPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
