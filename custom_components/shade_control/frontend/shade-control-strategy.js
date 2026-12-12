/**
 * Dashboard strategy: control and watch the blinds.
 *
 * Page "Blinds", for everyone in the house:
 *
 * - While the master switch is off: a banner saying that it's a simulation,
 *   and a button that turns it on.
 * - The house: the master switch, wind and rain protection, the shading
 *   and hot seasons, Re-send all.
 * - Several blinds at once: open, stop and close for all blinds, each floor
 *   (or area) and each facade that has blinds. The facade comes from the
 *   orientation of the blind's sun sensor, if that's a sun_exposure window,
 *   else from a label (the facades option).
 *   The commands go to the paced covers, so they are queued with the pause
 *   between them, and count as moves by hand.
 * - What the rules look at: the entities in the master switch's
 *   rule_inputs (presence, a holiday helper…), without the blinds' sun
 *   sensors, which are on the blinds' cards.
 * - One card per blind: the sun sensor (and the window's clear-sky sun
 *   until or next), the paced cover (open, close, position, slats), the
 *   target and the row that set it, the slats while they shade and any
 *   errors, the mode, and while a move by hand pauses the blind, a tile
 *   that ends the pause (until when, who moved it).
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
 * Page "Decisions", for whoever looks after the rules: the house's
 * protection and seasons, the sensors behind them, the rule inputs with
 * the rows using them (bold while in use), then per blind and awning why it has its target
 * (every row's state, the winning one marked), the reason, what's pending,
 * the last command, the inputs and any errors; the last 24 hours of
 * target, sun sensor and clear-sky sun; the logbook; Re-send. Each blind
 * also has a subview with only its part, where its name on the Blinds and
 * Awnings pages leads.
 *
 * Then sun_exposure's pages (today's sun, the views, a page per sunshine
 * detector), if it's installed, as its own strategy makes them.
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
 *     sun:              # optional: sun_exposure's options for its pages
 *       order: name
 *     facades:          # optional: facades by label, for blinds without
 *       east: label_east  # a sun_exposure window
 *     inputs:           # optional: entities to hide from or add to
 *       hide: [...]     # "What the rules look at"
 *       add: [...]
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
    turnOn: "Turn automation on",
    wind: "Wind protection",
    rain: "Rain protection",
    season: "Shading season",
    hot: "Hot season",
    resendAll: "Re-send all",
    several: "Several blinds at once",
    allBlinds: "All blinds",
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
    extend: "Extend",
    retract: "Retract",
    windIn: "**Wind protection** is on: the awnings are retracted.",
    rainIn: "**Rain protection** is on: the awnings are retracted.",
    windOn: "**Wind protection** is on",
    rainOn: "**Rain protection** is on",
    until: "until",
    decisions: "Decisions",
    why: "Why",
    row: "Row and its state",
    reason: "Reason",
    pending: "Pending until",
    lastCommand: "Last command",
    inputs_: "Inputs",
    simulated: "simulated",
    tilt: "Slats",
    history: "Last 24 hours",
    sunshine: "Sunshine",
    clearSky: "Clear sky",
    logbook: "Logbook",
    resend: "Re-send",
    slats: (pct) => `**Slats** at ${pct} %: just enough to block the sun.`,
    behind: "Sensors for seasons and protection",
    sensor: "Sensor",
    state: "State",
    threshold: (on, off) => `on from ${on}, off below ${off}`,
    rows: "Rows",
    entity: "Entity",
    inUse: "Bold: a row that is active for a blind now.",
    because: "Row",
    group: "Group",
    now: "Now",
    coverStates: {
      open: "open",
      partly: "partly open",
      closed: "closed",
      moving: "moving",
      other: "unavailable",
    },
    awningStates: {
      open: "out",
      partly: "partly out",
      closed: "in",
      moving: "moving",
      other: "unavailable",
    },
    // Entity states in the markdown cards (Home Assistant translates them
    // only in its own rows and tiles)
    states: { below_horizon: "below the horizon", above_horizon: "above the horizon", not_home: "away" },
    // Fixed English texts of shade_control (row names of the default list,
    // rule states, reasons, commands): none to translate in English
    phrases: [],
    reasons: [],
    commands: {},
    inputNames: {
      sun_sensor: "Sun sensor",
      shade_delay_enable: "Shade delay only while",
      open_delay_enable: "Open delay only while",
      profile_sensor: "Profile angle",
      open_limit_sensor: "Open limit",
      lowest_position_while: "Lowest position only while",
      highest_position_while: "Highest position only while",
      extra_wind_sensors: "Extra wind sensors",
      window_sensors: "Window sensors",
      occupancy_sensors: "Occupancy sensors",
    },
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
    turnOn: "Automatik einschalten",
    wind: "Windschutz",
    rain: "Regenschutz",
    season: "Beschattungssaison",
    hot: "Hitzesaison",
    resendAll: "Alle erneut senden",
    several: "Mehrere Storen zusammen",
    allBlinds: "Alle Storen",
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
    extend: "Ausfahren",
    retract: "Einfahren",
    windIn: "**Windschutz** ist an: die Markisen sind eingefahren.",
    rainIn: "**Regenschutz** ist an: die Markisen sind eingefahren.",
    windOn: "**Windschutz** ist an",
    rainOn: "**Regenschutz** ist an",
    until: "bis",
    decisions: "Entscheide",
    why: "Warum",
    row: "Zeile und ihr Zustand",
    reason: "Grund",
    pending: "Ausstehend bis",
    lastCommand: "Letzter Befehl",
    inputs_: "Eingänge",
    simulated: "simuliert",
    tilt: "Lamellen",
    history: "Letzte 24 Stunden",
    sunshine: "Sonnenschein",
    clearSky: "Klarer Himmel",
    logbook: "Logbuch",
    resend: "Erneut senden",
    slats: (pct) => `**Lamellen** auf ${pct} %: gerade genug gegen die Sonne.`,
    behind: "Sensoren für Saison und Schutz",
    sensor: "Sensor",
    state: "Zustand",
    threshold: (on, off) => `an ab ${on}, aus unter ${off}`,
    rows: "Zeilen",
    entity: "Entität",
    inUse: "Fett: eine Zeile, die jetzt für einen Store aktiv ist.",
    because: "Zeile",
    group: "Gruppe",
    now: "Jetzt",
    coverStates: {
      open: "offen",
      partly: "teilweise offen",
      closed: "geschlossen",
      moving: "fährt",
      other: "nicht verfügbar",
    },
    awningStates: {
      open: "ausgefahren",
      partly: "teilweise ausgefahren",
      closed: "eingefahren",
      moving: "fährt",
      other: "nicht verfügbar",
    },
    states: {
      on: "an",
      off: "aus",
      open: "offen",
      closed: "geschlossen",
      home: "zuhause",
      not_home: "abwesend",
      unknown: "unbekannt",
      unavailable: "nicht verfügbar",
      below_horizon: "unter dem Horizont",
      above_horizon: "über dem Horizont",
    },
    phrases: [
      // The default list's row names (stored in English)
      ["Wind protection", "Windschutz"],
      ["Rain protection", "Regenschutz"],
      ["Master switch off", "Automatik aus"],
      ["Manual override", "Manuelle Bedienung"],
      ["Mode is manual", "Modus ist manuell"],
      ["Mode is open, closed or shade", "Modus ist offen, geschlossen oder beschatten"],
      ["Heat: close fully", "Hitze: ganz schliessen"],
      ["Sun: shade", "Sonne: beschatten"],
      ["Otherwise open", "Sonst offen"],
      // Recipes added in English
      ["Night, nobody home, hot season", "Nacht, niemand zuhause, Hitzesaison"],
      ["Night, nobody home", "Nacht, niemand zuhause"],
      ["Night, someone home", "Nacht, jemand zuhause"],
      ["Down at dawn: keep until raised", "Unten bei Dämmerung: halten bis hochgefahren"],
      ["Bedroom at dawn: close until raised", "Schlafzimmer bei Dämmerung: schliessen bis hochgefahren"],
      ["Morning, workday", "Morgen, Arbeitstag"],
      ["Morning, weekend or holiday", "Morgen, Wochenende oder Feiertag"],
      ["Early morning, hot season", "Früher Morgen, Hitzesaison"],
      ["Calendar event running", "Kalendereintrag läuft"],
      ["Heat, someone home", "Hitze, jemand zuhause"],
      ["Door lockout", "Aussperrschutz Tür"],
      ["Night cooling", "Nachtauskühlung"],
      // Rule states in the trace
      [": inactive", ": inaktiv"],
      [": active", ": aktiv"],
      [": leaving until raised by hand", ": endet erst, wenn von Hand hochgefahren"],
      [" (at the latest ", " (spätestens "],
      [": entering until ", ": startet um "],
      [": leaving until ", ": endet um "],
      [": entering", ": startet"],
      [": leaving", ": endet"],
      ["(unknown: hold)", "(unbekannt: halten)"],
      [" (simulation)", " (Simulation)"],
      ["(test: true)", "(Test: wahr)"],
      ["(test: false)", "(Test: falsch)"],
    ],
    // Reasons: the start of the text, then parts anywhere in it
    reasons: [
      ["hold (", "halten ("],
      ["no rule", "keine Zeile"],
      ["unchanged", "unverändert"],
      ["would be sent", "würde gesendet"],
      ["cover unavailable: sent when it's back", "Store nicht verfügbar: wird gesendet, sobald er zurück ist"],
      ["mode set without sending: blind taken as it is", "Modus ohne Senden gesetzt: Store bleibt, wie er ist"],
      ["re-sent", "erneut gesendet"],
      ["sent", "gesendet"],
      ["): no command", "): kein Befehl"],
      [" (simulation: ", " (Simulation: "],
      [" (not below the lowest position, ", " (nicht unter der tiefsten Position, "],
      [" (not above the highest position, ", " (nicht über der höchsten Position, "],
    ],
    commands: {
      open: "offen",
      closed: "geschlossen",
      shade: "beschatten",
      protected: "geschützt",
    },
    inputNames: {
      sun_sensor: "Sonnensensor",
      shade_delay_enable: "Beschattungsverzögerung nur solange",
      open_delay_enable: "Öffnungsverzögerung nur solange",
      profile_sensor: "Profilwinkel",
      open_limit_sensor: "Öffnungsgrenze",
      lowest_position_while: "Tiefste Position nur solange",
      highest_position_while: "Höchste Position nur solange",
      extra_wind_sensors: "Zusätzliche Windsensoren",
      window_sensors: "Fenstersensoren",
      occupancy_sensors: "Anwesenheitssensoren",
    },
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

const SIDES = { north: "N", east: "E", south: "S", west: "W" };

/**
 * A blind's facade: from its sun_exposure window's orientation, else from a
 * label on its cover or device named in the config
 * (facades: { east: label_id, … }), else null.
 */
function blindFacade(blind, config) {
  if (blind.orientation !== null) return facade(blind.orientation);
  for (const [side, label] of Object.entries(config.facades || {})) {
    const labels = Array.isArray(label) ? label : [label];
    if (SIDES[side] && labels.some((l) => blind.labels?.includes(l))) return SIDES[side];
  }
  return null;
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
  const groupCovers = {};
  const blinds = new Map();
  for (const entity of entities) {
    if (entity.platform !== DOMAIN || entity.disabled_by) continue;
    const device = hass.devices?.[entity.device_id];
    if (!device) continue;
    const [domain] = entity.entity_id.split(".");
    const key = `${domain}.${entity.translation_key}`;
    if (device.model === "Controller") {
      if (CONTROLLER_ROLES[key]) controller[CONTROLLER_ROLES[key]] = entity.entity_id;
      // The group covers, by their key (unique ID <entry>_group_<key>)
      const group = domain === "cover" && entity.unique_id?.split("_group_")[1];
      if (group) groupCovers[group] = entity.entity_id;
      continue;
    }
    if (!blinds.has(device.id)) {
      const area = hass.areas?.[device.area_id];
      const floor = area?.floor_id ? hass.floors?.[area.floor_id] : null;
      blinds.set(device.id, {
        name: device.name_by_user || device.name || "",
        awning: device.model === "Awning",
        area: area?.name || null,
        areaId: area?.area_id || null,
        floor: floor
          ? { name: floor.name, level: floor.level ?? null, id: floor.floor_id }
          : null,
      });
    }
    const blind = blinds.get(device.id);
    if (domain === "cover") {
      blind.cover = entity.entity_id;
      blind.labels = [...(entity.labels || []), ...(device.labels || [])];
    }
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
    blind.clearSky = window?.clearSky ?? null;
    blind.sunshine = window?.sunshine ?? null;
    blind.sunUntil = window?.until ?? null;
    blind.sunNext = window?.next ?? null;
  }
  return {
    controller,
    groupCovers,
    blinds: [...blinds.values()].filter((b) => b.cover),
  };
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
  // The key of shade_control's group cover for it (groups.py)
  const key = (name) => {
    const first = named.get(name)[0];
    if (name === t.other) return null;
    if (by === "floor") return first.floor?.id ? `floor_${first.floor.id}` : null;
    return first.areaId ? `area_${first.areaId}` : null;
  };
  return [...named.keys()]
    .sort((a, b) => level(a) - level(b) || a.localeCompare(b))
    .map((name) => ({ name, blinds: named.get(name), key: key(name) }));
}

const SIDE_KEYS = { N: "facade_north", E: "facade_east", S: "facade_south", W: "facade_west" };

/**
 * shade_control's group cover for a group of blinds, if it has exactly
 * these blinds (a facade from a label, or a group_by other than its own,
 * may differ): its entity ID, else null.
 */
function groupCover(found, key, blinds, hass) {
  const entity = key && found.groupCovers[key];
  const members = entity && hass.states?.[entity]?.attributes?.entity_id;
  if (!Array.isArray(members)) return null;
  const covers = blinds.map((b) => b.cover).sort();
  const same =
    members.length === covers.length && [...members].sort().every((c, i) => c === covers[i]);
  return same ? entity : null;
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
      card: {
        type: "vertical-stack",
        cards: [
          { type: "markdown", content: t.simulation },
          tile(controller.automation, {
            name: t.turnOn,
            icon: "mdi:play",
            hide_state: true,
            tap_action: { action: "toggle" },
          }),
        ],
      },
      grid_options: { columns: "full" },
    });
  }
  return { type: "grid", column_span: columns, cards };
}

/**
 * Open, stop and close for a group of blinds, by their paced covers: one
 * row of buttons in the entities card, the group's name last. A button row
 * needs an entity; the group's first cover stands in (its state isn't
 * shown).
 */
function groupRows(name, blinds, t, awnings = false, group = null) {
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
  // One row per group: the buttons, then its name (after the buttons, so
  // they line up from row to row). With shade_control's group cover, the
  // name opens its dialog (position, slats); else it does nothing.
  const label = {
    entity: group || covers[0],
    name,
    show_name: true,
    show_icon: false,
    show_state: false,
    tap_action: group ? { action: "more-info" } : { action: "none" },
    hold_action: { action: "none" },
  };
  return [{ type: "buttons", entities: [...buttons, label] }];
}

/**
 * How many of each group's covers are open, partly open, closed, moving or
 * unavailable, as a markdown table that Home Assistant keeps up to date.
 */
function summaryMarkdown(groupList, t, awnings = false) {
  const words = awnings ? t.awningStates : t.coverStates;
  const groupsJson = JSON.stringify(groupList.map(([name, blinds]) => [name, blinds.map((b) => b.cover)]));
  return `| ${t.group} | ${t.now} |
|---|---|
{%- for name, covers in ${groupsJson} %}
{%- set n = namespace(open=0, partly=0, closed=0, moving=0, other=0) %}
{%- for c in covers %}
{%- set s = states(c) %}
{%- set pos = state_attr(c, 'current_position') %}
{%- if s == 'closed' %}{% set n.closed = n.closed + 1 %}
{%- elif s in ['opening', 'closing'] %}{% set n.moving = n.moving + 1 %}
{%- elif s == 'open' and pos is not none and pos < 100 %}{% set n.partly = n.partly + 1 %}
{%- elif s == 'open' %}{% set n.open = n.open + 1 %}
{%- else %}{% set n.other = n.other + 1 %}
{%- endif %}
{%- endfor %}
{%- set parts = namespace(items=[]) %}
{%- for key, word in [['open', '${words.open}'], ['partly', '${words.partly}'], ['closed', '${words.closed}'], ['moving', '${words.moving}'], ['other', '${words.other}']] %}
{%- set k = n[key] %}
{%- if k %}{% set parts.items = parts.items + [k ~ ' ' ~ word] %}{% endif %}
{%- endfor %}
| {{ name }} ({{ covers | length }}) | {{ parts.items | join(', ') }} |
{%- endfor %}`;
}

/** All blinds, each group, each facade that has blinds: one card. */
function severalSection(found, blinds, grouped, t, config, hass) {
  const list = [[t.allBlinds, blinds, "all_blinds"]];
  if (grouped.length > 1 || grouped[0].name !== null) {
    for (const group of grouped) list.push([group.name, group.blinds, group.key]);
  }
  for (const side of ["N", "E", "S", "W"]) {
    const facing = blinds.filter((b) => blindFacade(b, config) === side);
    if (facing.length) list.push([t.facades[side], facing, SIDE_KEYS[side]]);
  }
  return {
    type: "grid",
    cards: [
      {
        type: "vertical-stack",
        cards: [
          { type: "markdown", title: t.several, content: summaryMarkdown(list, t) },
          {
            type: "entities",
            entities: list.flatMap(([name, group, key]) =>
              groupRows(name, group, t, false, groupCover(found, key, group, hass))
            ),
          },
        ],
      },
    ],
  };
}

/**
 * The entities the rules look at, without the blinds' own sun sensors:
 * one card (a helper such as an input_boolean can be switched in it).
 */
function inputsSection(controller, blinds, hass, t, config) {
  const listed =
    hass.states?.[controller.automation]?.attributes?.rule_inputs || {};
  const sunSensors = new Set(blinds.map((b) => b.sun));
  const hide = new Set(config.inputs?.hide || []);
  const shown = [...Object.keys(listed), ...(config.inputs?.add || [])].filter(
    (entity, i, all) =>
      all.indexOf(entity) === i &&
      hass.states?.[entity] &&
      !sunSensors.has(entity) &&
      !hide.has(entity)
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
 * The sun at a blind, as heading badges: its sun sensor and, if that's a
 * sun_exposure window, until when the clear-sky sun shines in (while it
 * does) or when it comes next (while it doesn't), as on sun_exposure's
 * Today page.
 */
function sunBadges(blind, hass) {
  if (!blind.sun || !hass.states?.[blind.sun]) return [];
  const badges = [
    {
      type: "entity",
      entity: blind.sun,
      icon: "mdi:white-balance-sunny",
      show_state: true,
      color: "amber",
    },
  ];
  const now = blind.clearSky || blind.sunshine;
  const when = (entity, icon, state) =>
    entity && hass.states?.[entity]
      ? [
          {
            type: "entity",
            entity,
            icon,
            show_state: true,
            ...(now && blind.sunUntil
              ? { visibility: [{ condition: "state", entity: now, state }] }
              : {}),
          },
        ]
      : [];
  // Without "until", "next" is shown all the time
  badges.push(...when(blind.sunUntil, "mdi:weather-sunset-down", "on"));
  badges.push(...when(blind.sunNext, "mdi:weather-sunset-up", "off"));
  return badges;
}

/**
 * The row that set the target (translated: the target tile can only show
 * the attribute as it is), the slats while the rules shade with them, and
 * the blind's errors.
 */
function notesMarkdown(blind, t) {
  return `${macros(t)}{%- set t = '${blind.target}' -%}
{%- set rule = state_attr(t, 'rule') -%}
{%- set tilt = state_attr(t, 'tilt_target') -%}
{%- if rule %}${t.because} {{ tr(rule) }}{% endif %}
{%- if tilt is not none %}

${t.slats("{{ tilt }}")}{% endif %}
{%- for error in state_attr(t, 'errors') or [] %}
<ha-alert alert-type="error">{{ error }}</ha-alert>
{%- endfor %}`;
}

/** A blind's part of the paths of its own Decisions page. */
function blindSlug(blind) {
  return blind.cover.split(".")[1].replace(/_wrapper$/, "").replace(/_/g, "-");
}

/**
 * One blind: its name with the sun sensor as a badge, the cover, the target
 * and the row that set it, the mode, and the pause while there is one.
 */
function blindCard(blind, hass, t, decisionsPath) {
  const sun = sunBadges(blind, hass);
  const cards = [
    {
      type: "heading",
      heading: blind.name,
      heading_style: "title",
      icon: blind.awning ? "mdi:awning-outline" : "mdi:window-shutter",
      badges: sun,
      ...(decisionsPath
        ? {
            tap_action: {
              action: "navigate",
              navigation_path: `${decisionsPath}-${blindSlug(blind)}`,
            },
          }
        : {}),
    },
    tile(blind.cover, {
      name: t.position,
      features: coverFeatures(hass.states?.[blind.cover]),
      features_position: "bottom",
    }),
  ];
  if (blind.target) {
    cards.push(
      tile(blind.target, { name: t.target }),
      // Without a frame: it belongs to the target above it
      { type: "markdown", text_only: true, content: notesMarkdown(blind, t), show_empty: false }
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
        state_content: ["until", "cause"],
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
function blindSections(grouped, hass, t, columns, decisionsPath) {
  return grouped.map((group) => ({
    type: "grid",
    column_span: Math.min(group.blinds.length, columns),
    cards: [
      // The floor in large type, so it stands out from the blinds' names
      ...(group.name
        ? [
            {
              type: "markdown",
              text_only: true,
              content: `## ${group.name}`,
              grid_options: { columns: "full" },
            },
          ]
        : []),
      ...group.blinds.map((blind) => blindCard(blind, hass, t, decisionsPath)),
    ],
  }));
}

function blindsView(found, hass, t, config, decisionsPath) {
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
      severalSection(found, blinds, grouped, t, config, hass),
      inputsSection(found.controller, blinds, hass, t, config),
      ...blindSections(grouped, hass, t, columns, decisionsPath),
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

function awningsView(found, hass, t, config, decisionsPath) {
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
            type: "vertical-stack",
            cards: [
              { type: "markdown", content: summaryMarkdown([[t.allAwnings, awnings]], t, true) },
              {
                type: "entities",
                entities: groupRows(
                  t.allAwnings,
                  awnings,
                  t,
                  true,
                  groupCover(found, "all_awnings", awnings, hass)
                ),
              },
            ],
            grid_options: { columns: "full" },
          },
        ],
      },
      {
        type: "grid",
        column_span: Math.min(awnings.length, columns),
        cards: awnings.map((awning) => blindCard(awning, hass, t, decisionsPath)),
      },
    ],
  };
}

/**
 * Jinja macros for the markdown cards: tr() translates shade_control's
 * fixed English texts (row names, rule states; longest first, so a name
 * inside a longer one isn't replaced first), why() a reason (its start,
 * then the parts), state() an entity's state with its unit.
 */
function macros(t) {
  const longestFirst = (pairs) => [...pairs].sort((a, b) => b[0].length - a[0].length);
  const phrases = JSON.stringify(longestFirst(t.phrases));
  const starts = JSON.stringify(t.reasons.filter(([a]) => !a.startsWith(")") && !a.startsWith(" ")));
  const parts = JSON.stringify(
    longestFirst([...t.phrases, ...t.reasons.filter(([a]) => a.startsWith(")") || a.startsWith(" "))])
  );
  const states = JSON.stringify(t.states);
  const commands = JSON.stringify(t.commands);
  return `{%- macro tr(x) -%}
{%- set m = namespace(s=x | string) -%}
{%- for a, b in ${phrases} -%}{%- set m.s = m.s | replace(a, b) -%}{%- endfor -%}
{{ m.s }}
{%- endmacro -%}
{%- macro why(x) -%}
{%- set m = namespace(s=x | string, done=false) -%}
{%- for a, b in ${starts} if not m.done and m.s.startswith(a) -%}{%- set m.s = b ~ m.s[a | length:] -%}{%- set m.done = true -%}{%- endfor -%}
{%- for a, b in ${parts} -%}{%- set m.s = m.s | replace(a, b) -%}{%- endfor -%}
{{ m.s }}
{%- endmacro -%}
{%- macro state(e) -%}
{%- set s = states(e) -%}
{%- set unit = state_attr(e, 'unit_of_measurement') -%}
{{ ${states}.get(s, s) }}{{ ' ' ~ unit if unit else '' }}
{%- endmacro -%}
{%- macro command(c) -%}
{%- set words = c | list -%}
{{ ([${commands}.get(words[0] | string, words[0])] + words[1:]) | join(' ') }}
{%- endmacro -%}
`;
}

/**
 * Why a blind has its target, as a markdown template on its target sensor:
 * every row's state in a table (a list would make the rows' numbers an
 * ordered list; the winning row bold, the rows below it grey, a
 * simulation marked), then the reason, what's pending, the last command,
 * the slats, the inputs with their states and any errors.
 */
function whyMarkdown(blind, t) {
  const names = JSON.stringify(t.inputNames);
  return `${macros(t)}{%- set t = '${blind.target}' -%}
{%- set rule = state_attr(t, 'rule') -%}
{%- set sim = state_attr(t, 'simulation') -%}
{%- set ns = namespace(after=false) %}
| # | ${t.row} |
|---|---|
{%- for line in state_attr(t, 'trace') or [] %}
{%- set n, text = line.split('. ', 1) if '. ' in line else ['', line] %}
{%- if rule and line.startswith(rule ~ ': ') %}
| **{{ n }}** | **➜ {{ tr(text) }}**{{ ' (${t.simulated})' if sim else '' }} |
{%- set ns.after = true %}
{%- elif ns.after %}
| <font color="#8a8a8a">{{ n }}</font> | <font color="#8a8a8a">{{ tr(text) }}</font> |
{%- else %}
| {{ n }} | {{ tr(text) }} |
{%- endif %}
{%- endfor %}

| | |
|---|---|
| ${t.reason} | {{ why(state_attr(t, 'reason')) if state_attr(t, 'reason') else '–' }} |
{%- set p = state_attr(t, 'pending_until') %}
| ${t.pending} | {{ as_timestamp(p) | timestamp_custom('%H:%M') if p else '–' }} |
{%- set c = state_attr(t, 'last_command') %}
{%- set at = state_attr(t, 'last_command_at') %}
| ${t.lastCommand} | {{ command(c) if c else '–' }}{{ ' · ' ~ (as_timestamp(at) | timestamp_custom('%d.%m. %H:%M')) if at else '' }} |
{%- if state_attr(t, 'tilt_target') is not none %}
| ${t.tilt} | {{ state_attr(t, 'profile_angle') }}° → {{ state_attr(t, 'tilt_target') }} % |
{%- endif %}
{%- set names = ${names} %}
{%- for key, value in (state_attr(t, 'inputs') or {}).items() %}
{%- for e in ([value] if value is string else value) %}
| {{ names.get(key, key) if loop.first else '' }} | {{ state_attr(e, 'friendly_name') or e }}: **{{ state(e) }}** |
{%- endfor %}
{%- endfor %}
{%- for error in state_attr(t, 'errors') or [] %}

<ha-alert alert-type="error">{{ error }}</ha-alert>
{%- endfor %}`;
}

/**
 * The sensors behind the seasons and protection (from their attributes):
 * each with its state, and a season's threshold and hysteresis.
 */
function behindMarkdown(controller, t) {
  const rows = [
    ["season", t.season],
    ["hot", t.hot],
    ["wind", t.wind],
    ["rain", t.rain],
  ].filter(([role]) => controller[role]);
  if (!rows.length) return null;
  const threshold = t.threshold(
    "{{ th }}{{ unit }}",
    "{{ (th - state_attr(e, 'hysteresis')) | round(1) }}{{ unit }}"
  );
  const body = rows
    .map(
      ([role, name]) => `{%- set e = '${controller[role]}' %}
{%- set sensors = state_attr(e, 'sensors') if state_attr(e, 'sensors') is not none else [state_attr(e, 'sensor')] | reject('none') | list %}
{%- for s in sensors %}
{%- set unit = ' ' ~ state_attr(s, 'unit_of_measurement') if state_attr(s, 'unit_of_measurement') else '' %}
{%- set th = state_attr(e, 'threshold') %}
| ${name} | {{ state_attr(s, 'friendly_name') or s }} | {{ state(s) }} | {% if th is not none %}${threshold}{% endif %} |
{%- else %}
| ${name} | – | | |
{%- endfor %}`
    )
    .join("\n");
  return `${macros(t)}| | ${t.sensor} | ${t.state} | |
|---|---|---|---|
${body}`;
}

/**
 * Every entity the rules look at, with its state and the rows that use it;
 * a row in bold while it isn't inactive for some blind (from their traces).
 */
function ruleInputsMarkdown(controller, blinds, t) {
  if (!controller.automation) return null;
  const targets = JSON.stringify(blinds.map((b) => b.target).filter(Boolean));
  return `${macros(t)}{%- set ns = namespace(lines=[]) %}
{%- for tg in ${targets} %}
{%- for line in state_attr(tg, 'trace') or [] %}
{%- set ns.lines = ns.lines + [line.split('. ', 1)[1] if '. ' in line else line] %}
{%- endfor %}
{%- endfor %}
| ${t.entity} | ${t.state} | ${t.rows} |
|---|---|---|
{%- for e, rows in (state_attr('${controller.automation}', 'rule_inputs') or {}).items() %}
{%- set shown = namespace(items=[]) %}
{%- for row in rows %}
{%- set on = namespace(v=false) %}
{%- for text in ns.lines if text.startswith(row ~ ': ') and not text[(row | length) + 2:].startswith('inactive') %}{% set on.v = true %}{% endfor %}
{%- set shown.items = shown.items + ['**' ~ tr(row) ~ '**' if on.v else tr(row)] %}
{%- endfor %}
| {{ state_attr(e, 'friendly_name') or e }} | {{ state(e) }} | {{ shown.items | join('<br>') }} |
{%- endfor %}

<font color="#8a8a8a">${t.inUse}</font>`;
}

/** The house as on the Blinds page, and until when protection holds. */
function decisionsHouseSection(controller, t, columns) {
  const section = houseSection(controller, t, columns);
  const banners = [
    ["wind", t.windOn],
    ["rain", t.rainOn],
  ]
    .filter(([role]) => controller[role])
    .map(([role, text]) =>
      protectionBanner(
        controller[role],
        `${text}{% set u = state_attr('${controller[role]}', 'until') %}` +
          `{{ ' ${t.until} ' ~ (as_timestamp(u) | timestamp_custom('%H:%M')) if u else '' }}.`
      )
    );
  section.cards.splice(section.cards.length - 1, 0, ...banners);
  return section;
}

/** One blind or awning: why, the last 24 hours, the logbook, Re-send. */
function decisionsSection(blind, hass, t) {
  // Named by what they are: their own names all start with the window's.
  const history = [
    { entity: blind.target, name: t.target },
    { entity: blind.sun, name: t.sunshine },
    { entity: blind.clearSky, name: t.clearSky },
  ].filter(({ entity }) => entity && hass.states?.[entity]);
  const logbook = [blind.cover, blind.override, blind.mode].filter(Boolean);
  return {
    type: "grid",
    cards: [
      {
        type: "heading",
        heading: blind.name,
        heading_style: "title",
        icon: blind.awning ? "mdi:awning-outline" : "mdi:window-shutter",
        badges: blind.target
          ? [{ type: "entity", entity: blind.target, show_state: true }]
          : [],
      },
      ...(blind.target
        ? [{ type: "markdown", title: t.why, content: whyMarkdown(blind, t) }]
        : []),
      ...(history.length
        ? [{ type: "history-graph", title: t.history, hours_to_show: 24, entities: history }]
        : []),
      { type: "logbook", title: t.logbook, hours_to_show: 24, entities: logbook },
      ...(blind.resend
        ? [tile(blind.resend, { name: t.resend, hide_state: true })]
        : []),
    ],
  };
}

/**
 * The Decisions page (the house, what's behind it, the rule inputs, then
 * each blind, awnings last), and one subview per blind with just its
 * section, which its name on the other pages leads to.
 */
function decisionsViews(found, hass, t, config) {
  const columns = config.columns || DEFAULT_COLUMNS;
  const sorted = sortBlinds(found.blinds, hass);
  if (!sorted.length) return [];
  const blinds = [...sorted.filter((b) => !b.awning), ...sorted.filter((b) => b.awning)];
  const { controller } = found;
  const house = decisionsHouseSection(controller, t, columns);
  const behind = behindMarkdown(controller, t);
  const inputs = ruleInputsMarkdown(controller, blinds, t);
  const markdown = (title, content) =>
    content ? [{ type: "grid", cards: [{ type: "markdown", title, content }] }] : [];
  return [
    {
      title: t.decisions,
      path: "decisions",
      type: "sections",
      max_columns: columns,
      sections: [
        house,
        ...markdown(t.behind, behind),
        ...markdown(t.inputs, inputs),
        ...blinds.map((blind) => decisionsSection(blind, hass, t)),
      ],
    },
    ...blinds.map((blind) => ({
      title: blind.name,
      path: `decisions-${blindSlug(blind)}`,
      subview: true,
      type: "sections",
      max_columns: 1,
      sections: [decisionsSection(blind, hass, t)],
    })),
  ];
}

/**
 * sun_exposure's pages, from its strategy's generate (an interface between
 * the two repositories), with the sun: options. Without icons, so their
 * tabs show names as ours do. None if sun_exposure isn't there or fails.
 */
async function sunViews(sun, config, hass) {
  if (!sun?.generate) return [];
  try {
    const { views } = await sun.generate(config.sun ?? {}, hass);
    return (views ?? []).map(({ icon, ...view }) => view);
  } catch (err) {
    console.error("shade-control: sun_exposure's pages failed", err);
    return [];
  }
}

/** The Decisions page's path in this dashboard, or null outside one. */
function decisionsPath() {
  const dashboard = window.location?.pathname?.split("/")[1];
  return dashboard ? `/${dashboard}/decisions` : null;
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
    const path = decisionsPath();
    return {
      views: [
        blindsView(found, hass, t, config, path),
        awningsView(found, hass, t, config, path),
        ...decisionsViews(found, hass, t, config),
        ...(await sunViews(sun, config, hass)),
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
