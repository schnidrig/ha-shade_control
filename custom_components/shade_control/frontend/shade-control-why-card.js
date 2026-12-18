/**
 * The why card: why a blind or awning has its target.
 *
 *   type: custom:shade-control-why-card
 *   blind: cover.living_room   # the blind's paced cover
 *   name: Living room          # optional
 *
 * "Living room: why Shade?" with Re-send and, for admins, the controller's
 * and the blind's rules (see _editRules); every rule row of the target
 * sensor's trace with its state: the row that set the target marked (and
 * "simulated" while the master switch only simulates), the rows below it
 * grey (not checked); then the reason, what's pending, the last command,
 * the slats, each input with its state, and any errors.
 */

const VERSION = new URL(import.meta.url).search;
const {
  describeRow,
  escape,
  findBlind,
  formatTime,
  loadSelectorTexts,
  openRules,
  parseTrace,
  targetColour,
  texts,
  translate,
  translateCommand,
  translateReason,
} = await import(`./shade-control-common.js${VERSION}`);

const CARD = "shade-control-why-card";

const STYLE = `
  ha-card { padding: 18px; display: flex; flex-direction: column; gap: 14px; }
  .head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }
  .buttons { display: flex; flex-wrap: wrap; gap: 8px; }
  h2 { margin: 0; font-size: 18px; font-weight: 600; color: var(--primary-text-color);
    display: flex; align-items: center; gap: 8px; }
  h2 ha-icon { --mdc-icon-size: 22px; color: var(--secondary-text-color); }
  h2 .target { padding: 2px 10px; border-radius: 999px; font-size: 15px; }
  button.resend, button.rules { display: flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 8px;
    border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color);
    font: inherit; font-size: 13px; font-weight: 500; cursor: pointer; }
  button.resend ha-icon, button.rules ha-icon { --mdc-icon-size: 18px; }
  button:active { filter: brightness(0.92); }
  ha-card { container-type: inline-size; }
  table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 13px;
    border: 1px solid var(--divider-color); border-radius: 10px; overflow: hidden; }
  td { padding: 7px 10px; border-bottom: 1px solid var(--divider-color); vertical-align: top;
    color: var(--primary-text-color); }
  tr:last-child td { border-bottom: none; }
  td.n { width: 1.5em; color: var(--secondary-text-color); }
  th { padding: 7px 10px; text-align: left; font-size: 12px; font-weight: 600;
    color: var(--secondary-text-color); border-bottom: 1px solid var(--divider-color);
    background: color-mix(in srgb, var(--secondary-text-color) 6%, transparent); }
  td.state { text-align: right; white-space: nowrap; }
  td.when { color: var(--secondary-text-color); }
  .timing { display: block; font-size: 12px; color: var(--secondary-text-color); opacity: 0.85; }
  .sub { display: none; margin-top: 2px; font-size: 12px; font-weight: 400;
    color: var(--secondary-text-color); }
  /* Narrow: when and target under the row's name */
  @container (max-width: 440px) {
    th.wide, td.when, td.to { display: none; }
    .sub { display: block; }
  }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; }
  .badge.active { background: color-mix(in srgb, #16a34a 14%, transparent);
    color: color-mix(in srgb, #16a34a 70%, var(--primary-text-color)); }
  .badge.inactive { color: var(--secondary-text-color); }
  tr.won td { font-weight: 600; }
  tr.after td { color: var(--secondary-text-color); opacity: 0.7; }
  dl { margin: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 10px 24px; font-size: 13px; }
  dt { color: var(--secondary-text-color); font-size: 12px; }
  dd { margin: 2px 0 0; color: var(--primary-text-color); overflow-wrap: anywhere; }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
`;

class ShadeControlWhyCard extends HTMLElement {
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
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._blind === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 8;
  }

  async _find() {
    this._finding = true;
    try {
      [this._blind, this._selector] = await Promise.all([
        findBlind(this._hass, this._config.blind),
        loadSelectorTexts(this._hass),
      ]);
    } catch (err) {
      console.error(`${CARD}: finding ${this._config.blind} failed`, err);
      this._blind = null;
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  /** The target and the inputs: the card renders again when one changes. */
  _watched() {
    const b = this._blind;
    if (!b?.target) return [];
    const target = this._hass.states[b.target];
    const inputs = Object.values(target?.attributes?.inputs ?? {}).flat();
    return [target, ...inputs.map((e) => this._hass.states[e])];
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    }
    const watched = this._watched();
    const language = this._hass.language;
    if (this._seen && this._seen.language !== language) {
      this._selector = null;
      loadSelectorTexts(this._hass).then((selector) => {
        this._selector = selector;
        this._seen = null;
        this._render();
      });
    }
    if (
      this._seen &&
      this._seen.language === language &&
      this._seen.blind === this._blind &&
      this._seen.states.length === watched.length &&
      this._seen.states.every((s, i) => s === watched[i])
    ) {
      return;
    }
    this._seen = { language, blind: this._blind, states: watched };
    const t = texts(this._hass);
    let body = "";
    if (this._blind === null || (this._blind && !this._blind.target)) {
      body = `<div class="warning">${escape(t.card.notABlind)}</div>`;
    } else if (this._blind) {
      body = this._body(t);
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${body}</ha-card>`;
  }

  _body(t) {
    const hass = this._hass;
    const b = this._blind;
    const target = hass.states[b.target];
    const a = target?.attributes ?? {};
    const name = this._config.name || b.name;
    const colour = targetColour(target?.state, b.awning);
    const label = target ? hass.formatEntityState(target) : "–";
    const [before, after] = t.card.whyTitle("\u0000", "\u0001").split("\u0000");
    const [middle, end] = after.split("\u0001");
    const title = `${escape(before)}${escape(name)}${escape(middle)}<span class="target" style="background:
      color-mix(in srgb, ${colour} 16%, transparent); color: color-mix(in srgb, ${colour} 75%,
      var(--primary-text-color))">${escape(label)}</span>${escape(end)}`;
    const parts = [
      `<div class="head"><h2><ha-icon icon="${b.awning ? "mdi:awning-outline" : "mdi:window-shutter"}"></ha-icon>
        <span>${title}</span></h2>
        <div class="buttons">
        ${hass.user?.is_admin ? `<button class="rules" data-action="controller-rules"><ha-icon icon="mdi:cog"></ha-icon>${escape(t.card.controllerRules)}</button>
          <button class="rules" data-action="blind-rules"><ha-icon icon="mdi:pencil"></ha-icon>${escape(t.card.blindRules(b.awning))}</button>` : ""}
        ${b.resend ? `<button class="resend" data-action="resend"><ha-icon icon="mdi:send"></ha-icon>${escape(t.resend)}</button>` : ""}</div></div>`,
    ];

    // The rows: number, name, when it applies, its target, its state
    let after_ = false;
    const described = a.rows ?? [];
    const selector = this._selector ?? (() => "");
    const rows = (a.trace ?? []).map((line, i) => {
      const row = parseTrace(line);
      const won = !after_ && a.rule && String(line).startsWith(`${a.rule}: `);
      const cls = won ? "won" : after_ ? "after" : "";
      if (won) after_ = true;
      let state;
      if (cls === "after") state = `<span class="badge inactive">${escape(t.card.notChecked)}</span>`;
      else {
        const text = translate(`: ${row.state}`, t).slice(2);
        state = `<span class="badge ${row.active ? "active" : "inactive"}">${escape(text)}</span>`;
      }
      const mark = won ? "➜ " : "";
      const simulated = won && a.simulation ? ` (${t.simulated})` : "";
      const info = described[i] ? describeRow(described[i], this._hass, t, selector) : null;
      const timing = info?.timing ? `<span class="timing">${escape(info.timing)}</span>` : "";
      const when = info ? `${escape(info.when)}${timing}` : "";
      const to = info ? escape(info.target) : "";
      const sub = info ? `<span class="sub">${escape(info.when)}${info.timing ? ` · ${escape(info.timing)}` : ""} → ${to}</span>` : "";
      return `<tr class="${cls}"><td class="n">${escape(row.number)}</td>
        <td>${mark}${escape(translate(row.name, t))}${escape(simulated)}${sub}</td>
        <td class="when">${when}</td><td class="to">${to}</td><td class="state">${state}</td></tr>`;
    });
    const head = described.length
      ? `<tr><th>#</th><th>${escape(t.because)}</th><th class="wide">${escape(t.card.when)}</th>
          <th class="wide">${escape(t.card.to)}</th><th style="text-align: right">${escape(t.card.state)}</th></tr>`
      : "";
    if (rows.length) parts.push(`<table>${head}${rows.join("")}</table>`);

    // The details
    const items = [];
    const item = (k, v) => items.push(`<div><dt>${escape(k)}</dt><dd>${v}</dd></div>`);
    item(t.reason, escape(a.reason ? translateReason(a.reason, t) : "–"));
    const pending = a.pending_until ? new Date(a.pending_until) : null;
    item(t.pending, escape(pending && !Number.isNaN(pending.getTime()) ? formatTime(hass, pending) : "–"));
    if (a.last_command) {
      const at = a.last_command_at ? new Date(a.last_command_at) : null;
      const when = at && !Number.isNaN(at.getTime())
        ? ` · ${new Intl.DateTimeFormat(hass.locale?.language || "en", { day: "numeric", month: "numeric" }).format(at)} ${formatTime(hass, at)}`
        : "";
      item(t.lastCommand, escape(translateCommand(a.last_command, t) + when));
    } else item(t.lastCommand, "–");
    if (a.tilt_target != null) {
      const steps = a.tilt_steps ? ` (${a.tilt_steps_closed}/${a.tilt_steps})` : "";
      item(t.tilt, escape(`${a.profile_angle ?? "–"}° → ${a.tilt_target} %${steps}`));
    }
    for (const [key, value] of Object.entries(a.inputs ?? {})) {
      const list = Array.isArray(value) ? value : [value];
      const shown = list.map((e) => {
        const state = hass.states[e];
        const entityName = hass.entities?.[e]?.name || state?.attributes?.friendly_name || e;
        return `${escape(entityName)}: <strong>${escape(state ? hass.formatEntityState(state) : "–")}</strong>`;
      });
      item(t.inputNames[key] ?? key, shown.join("<br>"));
    }
    parts.push(`<dl>${items.join("")}</dl>`);
    for (const error of a.errors ?? []) {
      parts.push(`<ha-alert alert-type="error">${escape(error)}</ha-alert>`);
    }
    return parts.join("");
  }

  _click(ev) {
    const action = ev.target.closest?.("[data-action]")?.dataset.action;
    if (action === "resend" && this._blind?.resend) {
      this._hass.callService("button", "press", { entity_id: this._blind.resend });
    } else if (action === "controller-rules" || action === "blind-rules") {
      this._editRules(action === "controller-rules");
    }
  }

  /** The controller's or the blind's rules in Home Assistant's flow dialog. */
  async _editRules(controller) {
    const b = this._blind;
    try {
      await openRules(this, this._hass, b.target, controller, this._config.name || b.name);
    } catch (err) {
      console.error(`${CARD}: opening the rules failed`, err);
    }
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlWhyCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.whyPickerName,
    description: t.card.whyPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
