/**
 * What the dashboard strategy and the cards share: the texts in English and
 * German, the roles of a blind's entities, and finding the blinds, the
 * controller and the group covers in the registries (with sun_exposure's
 * windows, if it's installed).
 */

export const DOMAIN = "shade_control";
export const SUN_EXPOSURE = "ll-strategy-dashboard-sun-exposure";

// How long to wait for sun_exposure's strategy to load, when it's installed
export const SUN_EXPOSURE_WAIT = 3000;

export const TEXT = {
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
    awnings: "Awnings",
    allAwnings: "All awnings",
    extend: "Extend",
    retract: "Retract",
    awningsIn: "the awnings are retracted",
    windOn: "**Wind protection** is on",
    rainOn: "**Rain protection** is on",
    until: "until",
    decisions: "Decisions",
    why: "Why",
    row: "Row and its state",
    reason: "Reason",
    pending: "Pending until",
    lastCommand: "Last command",
    simulated: "simulated",
    tilt: "Slats",
    history: "Last 24 hours",
    sunshine: "Sunshine",
    clearSky: "Clear sky",
    logbook: "Logbook",
    resend: "Re-send",
    behind: "Sensors for seasons and protection",
    sensor: "Sensor",
    state: "State",
    threshold: (on, off) => `on from ${on}, off below ${off}`,
    rows: "Rows",
    entity: "Entity",
    inUse: "Bold: a row that is active for a blind now.",
    because: "Row",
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
    card: {
      positionOpen: "Open",
      positionClosed: "Closed",
      positionAt: (pct) => `${pct} % open`,
      awningIn: "In",
      awningOut: "Out",
      awningAt: (pct) => `${pct} % out`,
      sunUntil: (time) => `Sun now, until ${time}`,
      sunNext: (time) => `Next sun ${time}`,
      sunOn: "Sun now",
      sunOff: "No sun now",
      tomorrow: "tomorrow",
      pausedBy: (cause, until) => `Moved by hand (${cause}): paused${until}`,
      untilTime: (time) => ` until ${time}`,
      untilTarget: " until the target changes",
      end: "End",
      slatsHint: "set by the rules: just enough to block the sun",
      openSlats: "Open slats",
      closeSlats: "Close slats",
      notABlind: "Pick a blind or awning of Shade Control.",
      blind: "Blind or awning",
      name: "Name (optional)",
      noGroups: "No groups: add blinds to Shade Control.",
      count: (n, awnings) => (awnings ? `${n} awning${n === 1 ? "" : "s"}` : `${n} blind${n === 1 ? "" : "s"}`),
      title: "Title (optional)",
      groups: "Groups (optional)",
      groupsHelp: "Shade Control's group covers; without any, all of them.",
      groupsPickerName: "Shade Control groups",
      groupsPickerDescription:
        "Several blinds at once: per group how many are open or closed, and open, stop and close.",
      statusPickerName: "Shade Control house",
      statusPickerDescription:
        "The automation switch, wind and rain protection, the seasons, and Re-send all.",
      pickerName: "Shade Control blind",
      pickerDescription:
        "One blind or awning of Shade Control: target, sun, position, slats and mode.",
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
    awnings: "Markisen",
    allAwnings: "Alle Markisen",
    extend: "Ausfahren",
    retract: "Einfahren",
    awningsIn: "die Markisen sind eingefahren",
    windOn: "**Windschutz** ist an",
    rainOn: "**Regenschutz** ist an",
    until: "bis",
    decisions: "Entscheide",
    why: "Warum",
    row: "Zeile und ihr Zustand",
    reason: "Grund",
    pending: "Ausstehend bis",
    lastCommand: "Letzter Befehl",
    simulated: "simuliert",
    tilt: "Lamellen",
    history: "Letzte 24 Stunden",
    sunshine: "Sonnenschein",
    clearSky: "Klarer Himmel",
    logbook: "Logbuch",
    resend: "Erneut senden",
    behind: "Sensoren für Saison und Schutz",
    sensor: "Sensor",
    state: "Zustand",
    threshold: (on, off) => `an ab ${on}, aus unter ${off}`,
    rows: "Zeilen",
    entity: "Entität",
    inUse: "Fett: eine Zeile, die jetzt für einen Store aktiv ist.",
    because: "Zeile",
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
    card: {
      positionOpen: "Offen",
      positionClosed: "Geschlossen",
      positionAt: (pct) => `${pct} % offen`,
      awningIn: "Eingefahren",
      awningOut: "Ausgefahren",
      awningAt: (pct) => `${pct} % ausgefahren`,
      sunUntil: (time) => `Sonne jetzt, bis ${time}`,
      sunNext: (time) => `Nächste Sonne ${time}`,
      sunOn: "Sonne jetzt",
      sunOff: "Keine Sonne jetzt",
      tomorrow: "morgen",
      pausedBy: (cause, until) => `Von Hand bewegt (${cause}): pausiert${until}`,
      untilTime: (time) => ` bis ${time}`,
      untilTarget: ", bis das Ziel wechselt",
      end: "Beenden",
      slatsHint: "von den Regeln gesetzt: gerade genug gegen die Sonne",
      openSlats: "Lamellen öffnen",
      closeSlats: "Lamellen schliessen",
      notABlind: "Einen Store oder eine Markise von Shade Control wählen.",
      blind: "Store oder Markise",
      name: "Name (optional)",
      noGroups: "Keine Gruppen: Storen zu Shade Control hinzufügen.",
      count: (n, awnings) => (awnings ? `${n} Markise${n === 1 ? "" : "n"}` : `${n} Store${n === 1 ? "" : "n"}`),
      title: "Titel (optional)",
      groups: "Gruppen (optional)",
      groupsHelp: "Gruppen-Abdeckungen von Shade Control; ohne Auswahl alle.",
      groupsPickerName: "Shade Control Gruppen",
      groupsPickerDescription:
        "Mehrere Storen zusammen: pro Gruppe, wie viele offen oder geschlossen sind, und Öffnen, Stopp, Schliessen.",
      statusPickerName: "Shade Control Haus",
      statusPickerDescription:
        "Der Automatik-Schalter, Wind- und Regenschutz, die Saisons und Alle erneut senden.",
      pickerName: "Shade Control Store",
      pickerDescription:
        "Ein Store oder eine Markise von Shade Control: Ziel, Sonne, Position, Lamellen und Modus.",
    },
    noBlinds:
      "Noch keine Storen. Unter **Einstellungen → Geräte & Dienste → " +
      "Shade Control → Store hinzufügen** einen hinzufügen.",
  },
};

export function texts(hass) {
  return (hass.language || "en").startsWith("de") ? TEXT.de : TEXT.en;
}

// The entities of a blind and of the controller, by domain and translation
// key (users may rename entity IDs). A blind's paced cover has none.
export const BLIND_ROLES = {
  "select.mode": "mode",
  "select.awning_mode": "mode",
  "sensor.target": "target",
  "sensor.awning_target": "target",
  "binary_sensor.override": "override",
  "button.override_reset": "overrideReset",
  "button.resend": "resend",
};
export const CONTROLLER_ROLES = {
  "switch.automation": "automation",
  "binary_sensor.wind_protection": "wind",
  "binary_sensor.rain_protection": "rain",
  "binary_sensor.shading_season": "season",
  "binary_sensor.hot_season": "hot",
  "button.resend_all": "resendAll",
};

// The target sensor's inputs that can be an entity of a sun_exposure
// window, in the order they are tried
export const WINDOW_INPUTS = ["sun_sensor", "profile_sensor", "open_limit_sensor"];

// The modes offered for an awning
export const AWNING_MODES = ["manual", "closed", "shade", "auto"];

// Cover features (CoverEntityFeature)
export const OPEN_CLOSE = 1 | 2;
export const SET_POSITION = 4;
export const TILT = 16 | 32;
export const SET_TILT_POSITION = 128;

/** sun_exposure's strategy class, if it's installed (else null). */
export async function sunExposure(hass) {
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
 * sensor (from the target sensor's inputs) and, if one of the inputs is a
 * sun_exposure window's, the window's orientation and clear-sky sensors.
 * Only enabled entities.
 */
export function collect(entities, hass, windowEntities) {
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
    // The window: from the sun sensor, else from the other inputs that can
    // be a window's (a blind may have a sun sensor of its own, such as a
    // lux sensor, and still use its window's profile angle or open limit)
    let window = null;
    for (const key of WINDOW_INPUTS) {
      if (window || !windowEntities || typeof inputs[key] !== "string") continue;
      window = windowEntities(inputs[key], entities, hass);
    }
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

/**
 * The entity registry, fetched once and again when Home Assistant's own
 * copy changes (hass.entities is replaced on every registry change).
 * Every user may read it, not only admins.
 */
let registryCache = null;
export function registry(hass) {
  if (!registryCache || registryCache.entities !== hass.entities) {
    registryCache = {
      entities: hass.entities,
      list: hass.callWS({ type: "config/entity_registry/list" }),
    };
  }
  return registryCache.list;
}

/**
 * Everything collect() finds, for cards outside the strategy: the same
 * search, shared by all cards on a page until the registry changes.
 */
let foundCache = null;
export function findAll(hass) {
  const list = registry(hass);
  if (!foundCache || foundCache.list !== list) {
    foundCache = {
      list,
      found: Promise.all([list, sunExposure(hass)]).then(([entities, sun]) =>
        collect(entities, hass, sun?.windowEntities?.bind(sun) ?? null)
      ),
    };
  }
  return foundCache.found;
}

/** The blind or awning whose paced cover this is, or null. */
export async function findBlind(hass, cover) {
  const found = await findAll(hass);
  return found.blinds.find((b) => b.cover === cover) ?? null;
}

/**
 * shade_control's fixed English texts (row names, rule states) in the
 * user's language: longest first, so a name inside a longer one isn't
 * replaced first (as the tr() macro of the markdown cards does).
 */
export function translate(text, t) {
  let out = String(text ?? "");
  for (const [a, b] of [...t.phrases].sort((x, y) => y[0].length - x[0].length)) {
    out = out.split(a).join(b);
  }
  return out;
}

/** A time as HH:MM in the user's time zone (or the server's). */
export function formatTime(hass, date) {
  const zone =
    hass.locale?.time_zone === "server" ? hass.config?.time_zone : undefined;
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: zone,
  }).format(date);
}

/** The day of a date in the time zone formatTime uses, as YYYY-MM-DD. */
export function dayOf(hass, date) {
  const zone =
    hass.locale?.time_zone === "server" ? hass.config?.time_zone : undefined;
  return new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(date);
}

/** Text for HTML, with &, <, >, " and ' escaped. */
export function escape(text) {
  return String(text ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

/** An event for Home Assistant's frontend (hass-more-info, config-changed…). */
export function fire(node, type, detail) {
  node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}
