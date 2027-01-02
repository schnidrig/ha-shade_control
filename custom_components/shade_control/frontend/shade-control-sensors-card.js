/**
 * The sensors card: the sensors behind the seasons and protection.
 *
 *   type: custom:shade-control-sensors-card
 *   title: Sensors for seasons and protection   # optional (false: none)
 *
 * A tile each for the shading season, the hot season, wind and rain
 * protection: its state (marked in the status card's colour while on),
 * each sensor behind it with its state, and a season's threshold (on from,
 * off below), and whether a season is set by hand. A tap on a tile opens the controller's entity, on a sensor
 * the sensor's dialog.
 */

const VERSION = new URL(import.meta.url).search;
const { TILE_STYLE, escape, findAll, fire, onEnter, texts } = await import(
  `./shade-control-common.js${VERSION}`
);

const CARD = "shade-control-sensors-card";

// The tiles: role, text key, colour while on (as the status card's chips)
const TILES = [
  ["season", "season", "#d97706"],
  ["hot", "hot", "#dc2626"],
  ["wind", "wind", "#7c3aed"],
  ["rain", "rain", "#7c3aed"],
];

const STYLE = `${TILE_STYLE}
  .sensor { cursor: pointer; border-radius: 4px; }
  .sensor:hover { text-decoration: underline; }
`;

class ShadeControlSensorsCard extends HTMLElement {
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
    return 3;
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

  /** The sensors behind a controller entity (its sensors or sensor). */
  _sensors(state) {
    const a = state?.attributes ?? {};
    return (Array.isArray(a.sensors) ? a.sensors : [a.sensor]).filter(Boolean);
  }

  _render() {
    if (!this._config || !this._hass || !this._controller) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      const open = (ev) => {
        const target = ev.target.closest?.("[data-entity]");
        if (target) {
          ev.stopPropagation();
          fire(this, "hass-more-info", { entityId: target.dataset.entity });
        }
      };
      this.shadowRoot.addEventListener("click", open);
      onEnter(this.shadowRoot, open);
    }
    const hass = this._hass;
    const c = this._controller;
    const roles = TILES.filter(([role]) => c[role] && hass.states[c[role]]);
    const watched = roles.flatMap(([role]) => {
      const state = hass.states[c[role]];
      return [state, ...this._sensors(state).map((s) => hass.states[s])];
    });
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
    const tiles = roles.map(([role, key, colour]) => {
      const state = hass.states[c[role]];
      const a = state.attributes;
      const sensors = this._sensors(state).map((entity) => {
        const sensor = hass.states[entity];
        const name = hass.entities?.[entity]?.name || sensor?.attributes?.friendly_name || entity;
        const value = sensor ? hass.formatEntityState(sensor) : "–";
        return `<div class="sub sensor" data-entity="${escape(entity)}" role="button" tabindex="0">
          ${escape(name)}: <strong>${escape(value)}</strong></div>`;
      });
      if (!sensors.length) sensors.push(`<div class="sub">${escape(t.sensor)}: –</div>`);
      if (a.threshold != null) {
        const unit = hass.states[a.sensor]?.attributes?.unit_of_measurement;
        const withUnit = (n) => `${n}${unit ? ` ${unit}` : ""}`;
        const off = Math.round((a.threshold - (a.hysteresis ?? 0)) * 10) / 10;
        sensors.push(`<div class="sub">${escape(t.threshold(withUnit(a.threshold), withUnit(off)))}</div>`);
      }
      if (a.overridden) {
        const note = a.sensor ? t.byHand(hass.formatEntityState(state, a.automatic)) : t.byHandNoSensor;
        sensors.unshift(`<div class="sub">✋ ${escape(note)}</div>`);
      }
      return `<div class="tile ${state.state === "on" ? "on" : ""}" style="--tile-colour: ${colour}"
          data-entity="${escape(c[role])}" role="button" tabindex="0">
        <div class="top"><span class="name">${escape(t[key])}</span>
          <span class="state">${escape(hass.formatEntityState(state))}</span></div>
        ${sensors.join("")}
      </div>`;
    });
    const title = this._config.title === false ? "" : this._config.title || t.behind;
    const parts = [];
    if (title) parts.push(`<h2>${escape(title)}</h2>`);
    parts.push(`<div class="tiles">${tiles.join("")}</div>`);
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${parts.join("")}</ha-card>`;
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlSensorsCard);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.sensorsPickerName,
    description: t.card.sensorsPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
