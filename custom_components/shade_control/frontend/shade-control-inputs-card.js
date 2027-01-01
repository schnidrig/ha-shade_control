/**
 * The inputs card: what the rules look at.
 *
 *   type: custom:shade-control-inputs-card
 *   title: What the rules look at   # optional (false: none)
 *   rows: true                      # optional: the rows using each entity
 *   hide_sun_sensors: false         # optional: leave out the blinds' sun sensors
 *   add: [sensor.outdoor]           # optional: more entities
 *   hide: [sun.sun]                 # optional: entities left out
 *
 * Every entity in the rule conditions (the master switch's rule_inputs) as
 * a tile: its name and state and the rows that use it. A tile is marked
 * while one of its rows is active for some blind (from the blinds'
 * traces), and that row is bold. A tap opens the entity's dialog. The
 * blinds' sun sensors come last, under a heading of their own.
 */

const VERSION = new URL(import.meta.url).search;
const { TILE_STYLE, escape, findAll, fire, onEnter, parseTrace, texts, translate } = await import(
  `./shade-control-common.js${VERSION}`
);

const CARD = "shade-control-inputs-card";


class ShadeControlInputsCard extends HTMLElement {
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
    if (this._found === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 3;
  }

  async _find() {
    this._finding = true;
    try {
      this._found = await findAll(this._hass);
    } catch (err) {
      console.error(`${CARD}: finding the controller failed`, err);
      this._found = { controller: {}, blinds: [] };
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  /** The entities shown, in the order of rule_inputs, then those added. */
  _entities() {
    const hass = this._hass;
    const { controller, blinds } = this._found;
    const listed = hass.states[controller.automation]?.attributes?.rule_inputs || {};
    const hide = new Set(this._config.hide || []);
    if (this._config.hide_sun_sensors) for (const b of blinds) if (b.sun) hide.add(b.sun);
    return [...Object.keys(listed), ...(this._config.add || [])].filter(
      (entity, i, all) => all.indexOf(entity) === i && hass.states[entity] && !hide.has(entity)
    );
  }

  _render() {
    if (!this._config || !this._hass || !this._found) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      const open = (ev) => {
        const tile = ev.target.closest?.("[data-entity]");
        if (tile) fire(this, "hass-more-info", { entityId: tile.dataset.entity });
      };
      this.shadowRoot.addEventListener("click", open);
      onEnter(this.shadowRoot, open);
    }
    const hass = this._hass;
    const { controller, blinds } = this._found;
    const entities = this._entities();
    const watched = [
      hass.states[controller.automation],
      ...entities.map((e) => hass.states[e]),
      ...blinds.map((b) => hass.states[b.target]),
    ];
    const language = hass.language;
    if (
      this._seen &&
      this._seen.language === language &&
      this._seen.states.length === watched.length &&
      this._seen.states.every((s, i) => s === watched[i])
    ) {
      return;
    }
    this._seen = { language, states: watched };
    const t = texts(hass);
    const listed = hass.states[controller.automation]?.attributes?.rule_inputs || {};
    // The rows active for some blind now, by name
    const active = new Set();
    for (const b of blinds) {
      for (const line of hass.states[b.target]?.attributes?.trace || []) {
        const row = parseTrace(line);
        if (row.active) active.add(row.name);
      }
    }
    const showRows = this._config.rows !== false;
    const tile = (entity) => {
      const state = hass.states[entity];
      // The full name: the short one ("Sunshine") doesn't say whose it is
      const name = state.attributes.friendly_name || hass.entities?.[entity]?.name || entity;
      const rows = listed[entity] || [];
      const on = rows.some((row) => active.has(row));
      const used = rows
        .map((row) => (active.has(row) ? `<strong>${escape(translate(row, t))}</strong>` : escape(translate(row, t))))
        .join(", ");
      return `<div class="tile ${on ? "on" : ""}" data-entity="${escape(entity)}" role="button" tabindex="0">
        <div class="top"><span class="name">${escape(name)}</span>
          <span class="state">${escape(hass.formatEntityState(state))}</span></div>
        ${showRows && used ? `<div class="sub">${escape(t.rows)}: ${used}</div>` : ""}
      </div>`;
    };
    const sunSensors = new Set(blinds.map((b) => b.sun));
    const sun = entities.filter((e) => sunSensors.has(e));
    const others = entities.filter((e) => !sunSensors.has(e));
    const title = this._config.title === false ? "" : this._config.title || t.inputs;
    const parts = [];
    if (title) parts.push(`<h2>${escape(title)}</h2>`);
    if (entities.length) {
      if (others.length) parts.push(`<div class="tiles">${others.map(tile).join("")}</div>`);
      if (others.length && sun.length) parts.push(`<h3>${escape(t.sunInputs)}</h3>`);
      if (sun.length) parts.push(`<div class="tiles">${sun.map(tile).join("")}</div>`);
      if (showRows) parts.push(`<div class="note">${escape(t.inUse)}</div>`);
    } else parts.push(`<div class="note">${escape(t.card.noInputs)}</div>`);
    this.shadowRoot.innerHTML = `<style>${TILE_STYLE}
  h3 { margin: 6px 0 0; font-size: 14px; font-weight: 600; color: var(--secondary-text-color); }</style><ha-card>${parts.join("")}</ha-card>`;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlInputsCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.inputsPickerName,
    description: t.card.inputsPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
