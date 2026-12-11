/**
 * Dashboard strategy: control and watch the blinds.
 *
 * Page "Blinds", for everyone in the house:
 *
 * - While the master switch is off: a banner saying that it's a simulation.
 * - The house: the master switch, wind and rain protection, the shading
 *   and hot seasons, Re-send all.
 * - Several blinds at once: open, stop and close for all blinds, each floor
 *   (or area) and each facade that has blinds. The facade comes from the
 *   orientation of the blind's sun sensor, if that's a sun_exposure window.
 *   The commands go to the paced covers, so they are queued with the pause
 *   between them, and count as moves by hand.
 * - What the rules look at: the entities in the master switch's
 *   rule_inputs (presence, a holiday helper…), without the blinds' sun
 *   sensors, which are on the blinds' cards.
 * - One card per blind: the paced cover (open, close, position, slats),
 *   the target and the row that set it, the sun sensor, the mode, and while
 *   a move by hand pauses the blind, a tile that ends the pause.
 *
 * Page "Awnings" (only if there are any), for everyone in the house:
 *
 * - While wind or rain protection is on: a banner saying the awnings are in.
 * - Extend, stop and retract for all awnings, in one card.
 * - One card per awning, as for a blind; its mode offers manual, closed
 *   (in), shade (out) and auto (open retracts as closed does). An awning's
 *   mode and target have their own translation keys (awning_mode,
 *   awning_target), so they say in and out.
 *
 * Awnings aren't on the Blinds page. Blinds are grouped by the floor or the area
 * of their device, and ordered the way the sun goes round the house when
 * their sun sensor is a sun_exposure window, else by name. It reads the
 * registries, so it follows blinds being added, renamed or moved. The
 * integration loads this file itself (dashboard.py).
 *
 *   strategy:
 *     type: custom:shade-control
 *     columns: 3        # optional: the most blinds side by side
 *     group_by: floor   # optional: floor, area or none; by default floor if
 *                       # any blind's area has one, else area if any has one
 */

const DOMAIN = "shade_control";
const SUN_EXPOSURE = "ll-strategy-dashboard-sun-exposure";
const DEFAULT_COLUMNS = 3;
const GROUP_BY = ["floor", "area", "none"];
// How long to wait for sun_exposure's strategy to load, when it's installed
const SUN_EXPOSURE_WAIT = 3000;

const TEXT = {
  en: {
    blinds: "Blinds",
    other: "Other",
    simulation:
      "**Simulation:** the automation is off, so nothing is sent. The " +
      "targets show what would be sent. Wind and rain protection still act.",
    automation: "Automation",
    wind: "Wind protection",
    rain: "Rain protection",
    season: "Shading season",
    hot: "Hot season",
    resendAll: "Re-send all",
    several: "Several blinds at once",
    allBlinds: "All blinds",
    count: (n) => (n === 1 ? "1 blind" : `${n} blinds`),
    facades: { N: "North facade", E: "East facade", S: "South facade", W: "West facade" },
    open: "Open",
    stop: "Stop",
    close: "Close",
    inputs: "What the rules look at",
    target: "Target",
    position: "Position",
    mode: "Mode",
    paused: "Moved by hand: tap to end",
    awnings: "Awnings",
    allAwnings: "All awnings",
    awningCount: (n) => (n === 1 ? "1 awning" : `${n} awnings`),
    extend: "Extend",
    retract: "Retract",
    windIn: "**Wind protection** is on: the awnings are retracted.",
    rainIn: "**Rain protection** is on: the awnings are retracted.",
    noBlinds:
      "No blinds yet. Add one under **Settings → Devices & services → " +
      "Shade Control → Add blind**.",
  },
  de: {
    blinds: "Storen",
    other: "Andere",
    simulation:
      "**Simulation:** die Automatik ist aus, es wird nichts gesendet. Die " +
      "Ziele zeigen, was gesendet würde. Wind- und Regenschutz wirken " +
      "trotzdem.",
    automation: "Automatik",
    wind: "Windschutz",
    rain: "Regenschutz",
    season: "Beschattungssaison",
    hot: "Hitzesaison",
    resendAll: "Alle erneut senden",
    several: "Mehrere Storen zusammen",
    allBlinds: "Alle Storen",
    count: (n) => (n === 1 ? "1 Store" : `${n} Storen`),
    facades: { N: "Nordfassade", E: "Ostfassade", S: "Südfassade", W: "Westfassade" },
    open: "Öffnen",
    stop: "Stopp",
    close: "Schliessen",
    inputs: "Worauf die Regeln schauen",
    target: "Ziel",
    position: "Position",
    mode: "Modus",
    paused: "Von Hand bewegt: tippen zum Beenden",
    awnings: "Markisen",
    allAwnings: "Alle Markisen",
    awningCount: (n) => (n === 1 ? "1 Markise" : `${n} Markisen`),
    extend: "Ausfahren",
    retract: "Einfahren",
    windIn: "**Windschutz** ist an: die Markisen sind eingefahren.",
    rainIn: "**Regenschutz** ist an: die Markisen sind eingefahren.",
    noBlinds:
      "Noch keine Storen. Unter **Einstellungen → Geräte & Dienste → " +
      "Shade Control → Store hinzufügen** einen hinzufügen.",
  },
};

function texts(hass) {
  return (hass.language || "en").startsWith("de") ? TEXT.de : TEXT.en;
}

// The entities of a blind and of the controller, by domain and translation
// key (users may rename entity IDs). A blind's paced cover has none.
const BLIND_ROLES = {
  "select.mode": "mode",
  "select.awning_mode": "mode",
  "sensor.target": "target",
  "sensor.awning_target": "target",
  "binary_sensor.override": "override",
  "button.override_reset": "overrideReset",
  "button.resend": "resend",
};
const CONTROLLER_ROLES = {
  "switch.automation": "automation",
  "binary_sensor.wind_protection": "wind",
  "binary_sensor.rain_protection": "rain",
  "binary_sensor.shading_season": "season",
  "binary_sensor.hot_season": "hot",
  "button.resend_all": "resendAll",
};

// The modes offered for an awning
const AWNING_MODES = ["manual", "closed", "shade", "auto"];

// Cover features (CoverEntityFeature)
const OPEN_CLOSE = 1 | 2;
const SET_POSITION = 4;
const TILT = 16 | 32;
const SET_TILT_POSITION = 128;

/**
 * Where the sun is on its way round the house when it faces this azimuth
 * (as in sun_exposure's strategy): north, east, south, west in the
 * northern hemisphere.
 */
function sunOrder(orientation, latitude) {
  const azimuth = latitude < 0 ? 180 - orientation : orientation;
  return ((azimuth % 360) + 360) % 360;
}

/** The facade a window faces: within 45° of north, east, south or west. */
function facade(orientation) {
  const azimuth = ((orientation % 360) + 360) % 360;
  return ["N", "E", "S", "W"][Math.floor(((azimuth + 45) % 360) / 90)];
}

/** sun_exposure's strategy class, if it's installed (else null). */
async function sunExposure(hass) {
  if (customElements.get(SUN_EXPOSURE)) return customElements.get(SUN_EXPOSURE);
  if (!hass.config?.components?.includes("sun_exposure")) return null;
  const timeout = new Promise((resolve) =>
    setTimeout(() => resolve(null), SUN_EXPOSURE_WAIT)
  );
  return Promise.race([customElements.whenDefined(SUN_EXPOSURE), timeout]);
}

/**
 * The controller's entities, and the blinds and awnings: each with its
 * name, kind, area and floor (its device's), its entities by role, its sun
 * sensor (from the target sensor's inputs) and, if that is a sun_exposure
 * window, the window's orientation. Only enabled entities.
 */
function collect(entities, hass, windowEntities) {
  const controller = {};
  const blinds = new Map();
  for (const entity of entities) {
    if (entity.platform !== DOMAIN || entity.disabled_by) continue;
    const device = hass.devices?.[entity.device_id];
    if (!device) continue;
    const [domain] = entity.entity_id.split(".");
    const key = `${domain}.${entity.translation_key}`;
    if (device.model === "Controller") {
      if (CONTROLLER_ROLES[key]) controller[CONTROLLER_ROLES[key]] = entity.entity_id;
      continue;
    }
    if (!blinds.has(device.id)) {
      const area = hass.areas?.[device.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      blinds.set(device.id, {
        name: device.name_by_user || device.name || "",
        awning: device.model === "Awning",
        area: area?.name || null,
        floor: floor ? { name: floor.name, level: floor.level ?? null } : null,
      });
    }
    const blind = blinds.get(device.id);
    if (domain === "cover") blind.cover = entity.entity_id;
    else if (BLIND_ROLES[key]) blind[BLIND_ROLES[key]] = entity.entity_id;
  }
  for (const blind of blinds.values()) {
    const cover = hass.states?.[blind.cover];
    if (cover?.attributes?.device_class === "awning") blind.awning = true;
    const inputs = hass.states?.[blind.target]?.attributes?.inputs || {};
    blind.sun = inputs.sun_sensor || null;
    const window =
      blind.sun && windowEntities ? windowEntities(blind.sun, entities, hass) : null;
    blind.orientation = window?.orientation ?? null;
  }
  return { controller, blinds: [...blinds.values()].filter((b) => b.cover) };
}

function byName(a, b) {
  return a.name.localeCompare(b.name);
}

/** The blinds the way the sun goes round, then by name; without one, last. */
function sortBlinds(blinds, hass) {
  const latitude = hass.config?.latitude ?? 0;
  const position = (b) =>
    b.orientation === null ? Infinity : sunOrder(b.orientation, latitude);
  return [...blinds].sort((a, b) => position(a) - position(b) || byName(a, b));
}

/** floor if any blind's area has one, else area if any has one, else none. */
function groupBy(config, blinds) {
  if (GROUP_BY.includes(config.group_by)) return config.group_by;
  if (blinds.some((b) => b.floor)) return "floor";
  if (blinds.some((b) => b.area)) return "area";
  return "none";
}

/** The groups of blinds: [{ name, blinds }], floors by level, Other last. */
function groups(blinds, by, t) {
  if (by === "none") return [{ name: null, blinds }];
  const named = new Map();
  for (const blind of blinds) {
    const name = (by === "floor" ? blind.floor?.name : blind.area) || t.other;
    if (!named.has(name)) named.set(name, []);
    named.get(name).push(blind);
  }
  const level = (name) => {
    if (name === t.other) return Infinity;
    return by === "floor" ? named.get(name)[0].floor.level ?? Infinity : 0;
  };
  return [...named.keys()]
    .sort((a, b) => level(a) - level(b) || a.localeCompare(b))
    .map((name) => ({ name, blinds: named.get(name) }));
}

const tile = (entity, extra = {}) => ({ type: "tile", entity, ...extra });

/**
 * The house in one card: master switch (tap: on/off), protection, seasons,
 * Re-send all (tap: press).
 */
function houseSection(controller, t, columns) {
  const items = [
    ["automation", t.automation, "mdi:robot", { action: "toggle" }],
    ["wind", t.wind, "mdi:weather-windy"],
    ["rain", t.rain, "mdi:weather-pouring"],
    ["season", t.season, "mdi:sun-thermometer"],
    ["hot", t.hot, "mdi:thermometer-high"],
    [
      "resendAll",
      t.resendAll,
      "mdi:send",
      {
        action: "perform-action",
        perform_action: "button.press",
        target: { entity_id: controller.resendAll },
      },
    ],
  ]
    .filter(([role]) => controller[role])
    .map(([role, name, icon, tap]) => ({
      entity: controller[role],
      name,
      icon,
      ...(role === "resendAll" ? { show_state: false } : {}),
      ...(tap ? { tap_action: tap } : {}),
    }));
  const cards = [
    {
      type: "glance",
      entities: items,
      columns: items.length,
      state_color: true,
      grid_options: { columns: "full" },
    },
  ];
  if (controller.automation) {
    cards.unshift({
      type: "conditional",
      conditions: [
        { condition: "state", entity: controller.automation, state: "off" },
      ],
      card: { type: "markdown", content: t.simulation },
      grid_options: { columns: "full" },
    });
  }
  return { type: "grid", column_span: columns, cards };
}

/**
 * Open, stop and close for a group of blinds, by their paced covers: a
 * label and a row of buttons in the entities card. A button row needs an
 * entity; the group's first cover stands in (its state isn't shown).
 */
function groupRows(name, blinds, t, awnings = false) {
  const covers = blinds.map((b) => b.cover);
  const button = (icon, verb, action) => ({
    entity: covers[0],
    icon,
    name: verb,
    show_name: awnings,
    show_state: false,
    tap_action: {
      action: "perform-action",
      perform_action: `cover.${action}`,
      target: { entity_id: covers },
    },
    hold_action: { action: "none" },
  });
  // An awning's open_cover extends it, close_cover retracts it
  const buttons = awnings
    ? [
        button("mdi:arrow-expand-horizontal", t.extend, "open_cover"),
        button("mdi:stop", t.stop, "stop_cover"),
        button("mdi:arrow-collapse-horizontal", t.retract, "close_cover"),
      ]
    : [
        button("mdi:arrow-up", t.open, "open_cover"),
        button("mdi:stop", t.stop, "stop_cover"),
        button("mdi:arrow-down", t.close, "close_cover"),
      ];
  const count = awnings ? t.awningCount : t.count;
  return [
    { type: "section", label: `${name} · ${count(blinds.length)}` },
    { type: "buttons", entities: buttons },
  ];
}

/** All blinds, each group, each facade that has blinds: one card. */
function severalSection(blinds, grouped, t) {
  const rows = [groupRows(t.allBlinds, blinds, t)];
  if (grouped.length > 1 || grouped[0].name !== null) {
    for (const group of grouped) rows.push(groupRows(group.name, group.blinds, t));
  }
  for (const side of ["N", "E", "S", "W"]) {
    const facing = blinds.filter(
      (b) => b.orientation !== null && facade(b.orientation) === side
    );
    if (facing.length) rows.push(groupRows(t.facades[side], facing, t));
  }
  return {
    type: "grid",
    cards: [{ type: "entities", title: t.several, entities: rows.flat() }],
  };
}

/**
 * The entities the rules look at, without the blinds' own sun sensors:
 * one card (a helper such as an input_boolean can be switched in it).
 */
function inputsSection(controller, blinds, hass, t) {
  const listed =
    hass.states?.[controller.automation]?.attributes?.rule_inputs || {};
  const sunSensors = new Set(blinds.map((b) => b.sun));
  const shown = Object.keys(listed).filter(
    (entity) => hass.states?.[entity] && !sunSensors.has(entity)
  );
  if (!shown.length) return null;
  return {
    type: "grid",
    cards: [{ type: "entities", title: t.inputs, entities: shown, state_color: true }],
  };
}

/** The tile features of a cover: what it supports. */
function coverFeatures(state) {
  const supported = state?.attributes?.supported_features ?? 0;
  const features = [];
  if (supported & OPEN_CLOSE) features.push({ type: "cover-open-close" });
  if (supported & SET_POSITION) features.push({ type: "cover-position" });
  if (supported & SET_TILT_POSITION) features.push({ type: "cover-tilt-position" });
  else if (supported & TILT) features.push({ type: "cover-tilt" });
  return features;
}

/**
 * One blind: its name with the sun sensor as a badge, the cover, the target
 * and the row that set it, the mode, and the pause while there is one.
 */
function blindCard(blind, hass, t) {
  const sun =
    blind.sun && hass.states?.[blind.sun]
      ? [
          {
            type: "entity",
            entity: blind.sun,
            icon: "mdi:white-balance-sunny",
            show_state: true,
            color: "amber",
          },
        ]
      : [];
  const cards = [
    { type: "heading", heading: blind.name, heading_style: "title", badges: sun },
    tile(blind.cover, {
      name: t.position,
      features: coverFeatures(hass.states?.[blind.cover]),
      features_position: "bottom",
    }),
  ];
  if (blind.target) {
    cards.push(
      tile(blind.target, { name: t.target, state_content: ["state", "rule"] })
    );
  }
  if (blind.mode) {
    cards.push(
      tile(blind.mode, {
        name: t.mode,
        hide_state: true,
        // Awnings: open and closed both retract, so closed (in) is enough
        features: [
          blind.awning
            ? { type: "select-options", options: AWNING_MODES }
            : { type: "select-options" },
        ],
      })
    );
  }
  if (blind.override && blind.overrideReset) {
    cards.push({
      type: "conditional",
      conditions: [{ condition: "state", entity: blind.override, state: "on" }],
      card: tile(blind.override, {
        name: t.paused,
        icon: "mdi:hand-back-right",
        state_content: ["until"],
        tap_action: {
          action: "perform-action",
          perform_action: "button.press",
          target: { entity_id: blind.overrideReset },
        },
      }),
    });
  }
  return { type: "vertical-stack", cards, grid_options: { columns: 12 } };
}

/** One section per group of blinds, as wide as its blinds (up to columns). */
function blindSections(grouped, hass, t, columns) {
  return grouped.map((group) => ({
    type: "grid",
    column_span: Math.min(group.blinds.length, columns),
    cards: [
      ...(group.name ? [{ type: "heading", heading: group.name }] : []),
      ...group.blinds.map((blind) => blindCard(blind, hass, t)),
    ],
  }));
}

function blindsView(found, hass, t, config) {
  const columns = config.columns || DEFAULT_COLUMNS;
  // No icons: the tabs show the pages' names
  const base = { title: t.blinds, path: "blinds" };
  const blinds = sortBlinds(
    found.blinds.filter((b) => !b.awning),
    hass
  );
  if (!blinds.length) {
    return { ...base, cards: [{ type: "markdown", content: t.noBlinds }] };
  }
  const grouped = groups(blinds, groupBy(config, blinds), t);
  return {
    ...base,
    type: "sections",
    max_columns: columns,
    sections: [
      houseSection(found.controller, t, columns),
      severalSection(blinds, grouped, t),
      inputsSection(found.controller, blinds, hass, t),
      ...blindSections(grouped, hass, t, columns),
    ].filter(Boolean),
  };
}

/** A banner while wind or rain protection is on. */
function protectionBanner(entity, content) {
  return {
    type: "conditional",
    conditions: [{ condition: "state", entity, state: "on" }],
    card: { type: "markdown", content },
    grid_options: { columns: "full" },
  };
}

function awningsView(found, hass, t, config) {
  const columns = config.columns || DEFAULT_COLUMNS;
  const awnings = sortBlinds(
    found.blinds.filter((b) => b.awning),
    hass
  );
  if (!awnings.length) return null;
  const { controller } = found;
  return {
    title: t.awnings,
    path: "awnings",
    type: "sections",
    max_columns: columns,
    sections: [
      {
        type: "grid",
        column_span: columns,
        cards: [
          ...(controller.wind ? [protectionBanner(controller.wind, t.windIn)] : []),
          ...(controller.rain ? [protectionBanner(controller.rain, t.rainIn)] : []),
          {
            type: "entities",
            entities: groupRows(t.allAwnings, awnings, t, true),
            grid_options: { columns: "full" },
          },
        ],
      },
      {
        type: "grid",
        column_span: Math.min(awnings.length, columns),
        cards: awnings.map((awning) => blindCard(awning, hass, t)),
      },
    ],
  };
}

class ShadeControlDashboardStrategy extends HTMLElement {
  static getCreateSuggestions() {
    return { title: "Shade Control", icon: "mdi:blinds" };
  }

  static async generate(config, hass) {
    const [entities, sun] = await Promise.all([
      hass.callWS({ type: "config/entity_registry/list" }),
      sunExposure(hass),
    ]);
    const windowEntities = sun?.windowEntities?.bind(sun) ?? null;
    const found = collect(entities, hass, windowEntities);
    const t = texts(hass);
    return {
      views: [
        blindsView(found, hass, t, config),
        awningsView(found, hass, t, config),
      ].filter(Boolean),
    };
  }
}

customElements.define(
  "ll-strategy-dashboard-shade-control",
  ShadeControlDashboardStrategy
);

window.customStrategies = window.customStrategies || [];
window.customStrategies.push({
  type: "shade-control",
  strategyType: "dashboard",
  name: "Shade Control",
  description:
    "Control and watch your blinds and awnings: the house, several blinds " +
    "at once, and one card per blind or awning.",
  documentationURL: "https://github.com/schnidrig/ha-shade_control#dashboard",
});
