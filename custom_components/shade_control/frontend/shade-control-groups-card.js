/**
 * The groups card: several blinds at once, one row per group.
 *
 *   type: custom:shade-control-groups-card
 *   title: Several blinds at once   # optional
 *   groups:                         # optional: by default every group
 *     - cover.shade_control_all_blinds   # cover of shade_control
 *     - name: Bedrooms                   # or any blinds' paced covers
 *       covers: [cover.bedroom_1, cover.bedroom_2]
 *
 * Each row: the group's name (tap: the group cover's dialog, with position
 * and slats), how many of its covers are open, partly open, closed,
 * moving or unavailable, and open, stop and close (for awnings: extend,
 * stop, retract). The commands go to the group cover, which passes them
 * to its blinds' paced covers, or to the paced covers listed: queued, and
 * moves by hand. A wide card has its rows side by side.
 *
 * By default the rows are shade_control's group covers: all blinds, the
 * floors (by level) or areas, the facades (north, east, south, west), all
 * awnings.
 */

const VERSION = new URL(import.meta.url).search;
const { DOMAIN, escape, findAll, fire, texts } = await import(
  `./shade-control-common.js${VERSION}`
);

const CARD = "shade-control-groups-card";
const FACADES = ["facade_north", "facade_east", "facade_south", "facade_west"];
const SIDES = { facade_north: "N", facade_east: "E", facade_south: "S", facade_west: "W" };

/** The group covers in their order: all, floors or areas, facades, awnings. */
function defaultGroups(found, hass) {
  const covers = found.groupCovers;
  const rank = (key) => {
    if (key === "all_blinds") return [0, 0];
    if (key.startsWith("floor_")) {
      const level = hass.floors?.[key.slice(6)]?.level;
      return [1, level ?? 999];
    }
    if (key.startsWith("area_")) return [1, 0];
    if (FACADES.includes(key)) return [2, FACADES.indexOf(key)];
    return [3, 0];
  };
  return Object.keys(covers)
    .sort((a, b) => {
      const [x, y] = [rank(a), rank(b)];
      return x[0] - y[0] || x[1] - y[1] || a.localeCompare(b);
    })
    .map((key) => ({ cover: covers[key], key }));
}

/** A group's name: from the config, else by its key, else its cover's. */
function groupName(group, hass, t) {
  if (group.name) return group.name;
  const key = group.key;
  if (key === "all_blinds") return t.allBlinds;
  if (key === "all_awnings") return t.allAwnings;
  if (key && SIDES[key]) return t.facades[SIDES[key]];
  if (key?.startsWith("floor_")) return hass.floors?.[key.slice(6)]?.name ?? key;
  if (key?.startsWith("area_")) return hass.areas?.[key.slice(5)]?.name ?? key;
  const state = hass.states[group.cover];
  return hass.entities?.[group.cover]?.name || state?.attributes?.friendly_name || group.cover;
}

/** How many covers are open, partly open, closed, moving, unavailable. */
function counts(covers, hass) {
  const n = { open: 0, partly: 0, closed: 0, moving: 0, other: 0 };
  for (const cover of covers) {
    const state = hass.states[cover];
    const position = state?.attributes?.current_position;
    if (state?.state === "closed") n.closed++;
    else if (["opening", "closing"].includes(state?.state)) n.moving++;
    else if (state?.state === "open" && typeof position === "number" && position < 100) n.partly++;
    else if (state?.state === "open") n.open++;
    else n.other++;
  }
  return n;
}

const STYLE = `
  ha-card { padding: 16px; display: flex; flex-direction: column; }
  h2 { margin: 0 0 6px; font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  /* As many groups side by side as fit; the lines above the top ones are cut off */
  .groups { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
    column-gap: 32px; overflow: hidden; }
  .group { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 8px 0;
    margin-top: -1px; border-top: 1px solid var(--divider-color); }
  .what { flex: 1 1 120px; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .name { align-self: flex-start; padding: 0; border: none; background: none; font: inherit; font-size: 14px;
    font-weight: 600; color: var(--primary-text-color); text-align: left; }
  .name.link { cursor: pointer; }
  .name.link::after { content: " ›"; color: var(--secondary-text-color); font-weight: 400; }
  .count { font-size: 12px; color: var(--secondary-text-color); }
  .buttons { display: flex; gap: 6px; }
  button.icon { width: 44px; height: 36px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff); color: var(--primary-text-color);
    cursor: pointer; display: flex; align-items: center; justify-content: center; padding: 0; }
  button.icon ha-icon { --mdc-icon-size: 20px; }
  button.text { padding: 8px 12px; min-height: 36px; border-radius: 8px;
    border: 1px solid var(--divider-color); background: var(--card-background-color, #fff);
    color: var(--primary-text-color); font: inherit; font-size: 13px; font-weight: 500; cursor: pointer; }
  button:active { filter: brightness(0.92); }
  .warning { font-size: 13px; color: var(--secondary-text-color); }
`;

class ShadeControlGroupsCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement(`${CARD}-editor`);
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    if (config.groups !== undefined && !Array.isArray(config.groups)) {
      throw new Error("groups: a list of group covers or {name, covers}");
    }
    this._config = config;
    this._found = undefined;
    this._seen = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._found === undefined && !this._finding) this._find();
    this._render();
  }

  getCardSize() {
    return 1 + (this._rows?.length ?? 4);
  }

  async _find() {
    this._finding = true;
    try {
      this._found = await findAll(this._hass);
    } catch (err) {
      console.error(`${CARD}: finding the groups failed`, err);
      this._found = null;
    }
    this._finding = false;
    this._seen = null;
    this._render();
  }

  /** The rows: [{ name, cover, covers, awnings }]. */
  _groups() {
    const hass = this._hass;
    const t = texts(hass);
    const configured = this._config.groups;
    const keyOf = (cover) =>
      Object.entries(this._found?.groupCovers ?? {}).find(([, c]) => c === cover)?.[0];
    const list = configured
      ? configured.map((g) => (typeof g === "string" ? { cover: g, key: keyOf(g) } : { ...g, key: g.cover ? keyOf(g.cover) : undefined }))
      : this._found
        ? defaultGroups(this._found, hass)
        : [];
    return list
      .map((group) => {
        const state = group.cover ? hass.states[group.cover] : null;
        const covers = group.covers ?? state?.attributes?.entity_id ?? [];
        const awnings =
          group.awnings ??
          (state
            ? state.attributes.device_class === "awning"
            : covers.length > 0 &&
              covers.every((c) => hass.states[c]?.attributes?.device_class === "awning"));
        return { name: groupName(group, hass, t), cover: state ? group.cover : null, covers, awnings };
      })
      .filter((group) => group.covers.length);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
    }
    const rows = this._found === undefined && !this._config.groups ? [] : this._groups();
    const watched = rows.flatMap((r) => [r.cover, ...r.covers]).map((e) => this._hass.states[e]);
    const language = this._hass.language;
    if (
      this._seen &&
      this._seen.language === language &&
      this._seen.found === this._found &&
      this._seen.states.length === watched.length &&
      this._seen.states.every((s, i) => s === watched[i])
    ) {
      return;
    }
    this._seen = { language, found: this._found, states: watched };
    this._rows = rows;
    const t = texts(this._hass);
    const title = this._config.title ? `<h2>${escape(this._config.title)}</h2>` : "";
    const body = rows.length
      ? `<div class="groups">${rows.map((row, i) => this._row(row, i, t)).join("")}</div>`
      : this._found === undefined
        ? ""
        : `<div class="warning">${escape(t.card.noGroups)}</div>`;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>${title}${body}</ha-card>`;
  }

  _row(row, i, t) {
    const words = row.awnings ? t.awningStates : t.coverStates;
    const n = counts(row.covers, this._hass);
    const parts = ["open", "partly", "closed", "moving", "other"]
      .filter((k) => n[k])
      .map((k) => `${n[k]} ${words[k]}`);
    const count = `${t.card.count(row.covers.length, row.awnings)} · ${parts.join(", ")}`;
    const name = row.cover
      ? `<button class="name link" data-action="more-info" data-row="${i}">${escape(row.name)}</button>`
      : `<span class="name">${escape(row.name)}</span>`;
    const icon = (service, mdi, label) =>
      `<button class="icon" data-action="cover" data-service="${service}" data-row="${i}"
        aria-label="${escape(`${label}: ${row.name}`)}" title="${escape(label)}"><ha-icon icon="${mdi}"></ha-icon></button>`;
    const text = (service, label) =>
      `<button class="text" data-action="cover" data-service="${service}" data-row="${i}"
        aria-label="${escape(`${label}: ${row.name}`)}">${escape(label)}</button>`;
    // An awning's open_cover extends it, close_cover retracts it (in the
    // blind card's order: in on the left, by the wall)
    const buttons = row.awnings
      ? text("close_cover", t.retract) + text("stop_cover", t.stop) + text("open_cover", t.extend)
      : icon("open_cover", "mdi:arrow-up", t.open) +
        icon("stop_cover", "mdi:stop", t.stop) +
        icon("close_cover", "mdi:arrow-down", t.close);
    return `<div class="group"><div class="what">${name}<span class="count">${escape(count)}</span></div>
      <div class="buttons">${buttons}</div></div>`;
  }

  _click(ev) {
    const button = ev.target.closest?.("[data-action]");
    const row = button && this._rows?.[Number(button.dataset.row)];
    if (!row) return;
    if (button.dataset.action === "more-info") {
      fire(this, "hass-more-info", { entityId: row.cover });
    } else {
      this._hass.callService("cover", button.dataset.service, {
        entity_id: row.cover ?? row.covers,
      });
    }
  }
}

/** The card's settings: a title and the groups (group covers). */
class ShadeControlGroupsCardEditor extends HTMLElement {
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
      this._form.addEventListener("value-changed", (ev) => {
        const config = { ...ev.detail.value };
        if (!config.groups?.length) delete config.groups;
        fire(this, "config-changed", { config });
      });
      this.appendChild(this._form);
    }
    const t = texts(this._hass);
    this._form.hass = this._hass;
    // Only group covers given by entity ID can be edited here
    this._form.data = {
      ...this._config,
      groups: (this._config.groups ?? []).filter((g) => typeof g === "string"),
    };
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      {
        name: "groups",
        selector: { entity: { multiple: true, filter: { integration: DOMAIN, domain: "cover" } } },
      },
    ];
    this._form.computeLabel = (schema) => t.card[schema.name] ?? schema.name;
    this._form.computeHelper = (schema) => (schema.name === "groups" ? t.card.groupsHelp : undefined);
  }
}

if (!customElements.get(CARD)) {
  customElements.define(CARD, ShadeControlGroupsCard);
  customElements.define(`${CARD}-editor`, ShadeControlGroupsCardEditor);
  const t = texts({ language: document.documentElement.lang || navigator.language });
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD,
    name: t.card.groupsPickerName,
    description: t.card.groupsPickerDescription,
    preview: true,
    documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
  });
}
