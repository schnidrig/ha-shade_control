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
    seasonSelect: "Season",
    byHand: (automatic) => `set by hand, the sensor says: ${automatic}`,
    byHandNoSensor: "set by hand",
    resendAll: "Re-send all",
    several: "Several blinds at once",
    allBlinds: "All blinds",
    facades: { N: "North facade", E: "East facade", S: "South facade", W: "West facade" },
    open: "Open",
    stop: "Stop",
    close: "Close",
    inputs: "What the rules look at",
    sunInputs: "Sun on each window and awning",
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
    reason: "Reason",
    pending: "Pending until",
    lastCommand: "Last command",
    simulated: "simulated",
    tilt: "Slats",
    sunshine: "Sunshine",
    clearSky: "Clear sky",
    position: "Position",
    handMoveHint: "Marks: moves by hand. Click one for details.",
    logbook: "Logbook",
    resend: "Re-send",
    behind: "Sensors for seasons and protection",
    sensor: "Sensor",
    threshold: (on, off) => `on from ${on}, off below ${off}`,
    rows: "Rows",
    inUse: "Marked, row in bold: used by a row that is active for a blind now.",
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
      open_limit_awning_sensor: "Open limit with awning",
      extension_sensor: "Extension",
      valance_sensor: "Valance",
      valance_cover: "Valance cover",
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
      // A motorised valance (its cover counts like an awning's: 0 up)
      valanceUp: "Valance up",
      valanceDown: "Valance down",
      valanceAt: (pct) => `Valance ${pct} % down`,
      raiseValance: "Raise the valance",
      lowerValance: "Lower the valance",
      sunUntil: (time) => `Sun now, until ${time}`,
      sunNext: (time) => `Next sun ${time}`,
      sunOn: "Sun now",
      sunOff: "No sun now",
      sunDay: (periods) => `Clear-sky sun today: ${periods || "none"}`,
      showView: "View out of the window",
      enlargeView: "Enlarge the view",
      tomorrow: "tomorrow",
      ignoreAwning: "Ignore the awning",
      overrideBy: (cause, until) => `Moved by hand (${cause}): manual override${until}`,
      overrideMove: (move, until) => `${move}. Manual override${until}`,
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
      whyTitle: (name, target) => `${name}: why ${target}?`,
      today: "Today",
      forecast: "The clear-sky sun ahead of now is the forecast.",
      notChecked: "not checked",
      whyPickerName: "Shade Control why",
      whyPickerDescription:
        "Why a blind has its target: every rule row and its state, the reason, the last command and the inputs.",
      controllerRules: "Controller rules",
      blindRules: (awning) => (awning ? "Awning's rules" : "Blind's rules"),
      controllerRulesHint:
        "Press ⚙ next to “Shade control” at the top: it opens at the rules (within 2 minutes, once).",
      blindRulesHint: (name) => `Press ⚙ next to “${name}”: it opens at its rules (within 2 minutes, once).`,
      inputsPickerName: "Shade Control rule inputs",
      inputsPickerDescription: "What the rules look at: every entity in the rule conditions with its state and the rows using it.",
      noInputs: "The rules look at no entities.",
      sensorsPickerName: "Shade Control sensors",
      sensorsPickerDescription: "The sensors behind the shading and hot seasons and wind and rain protection, with the thresholds.",
      yesterdayTitle: "Yesterday",
      previousDay: "Previous day",
      nextDay: "Next day",
      pickDay: "Pick a day",
      logPickerName: "Shade Control log",
      logPickerDescription:
        "What happened to one blind: target changes with their row and reason, commands sent, hand moves, mode changes and moves. A click opens the entity.",
      log: {
        target: (state, rule) => (rule ? `Target ${state} (${rule})` : `Target ${state}`),
        sent: (command) => `Sent: ${command}`,
        override: (cause, until) => `Moved by hand${cause ? ` (${cause})` : ""}: manual override${until ? ` until ${until}` : ""}`,
        nextTarget: "the next target change",
        overrideEnd: "Manual override ended",
        causes: { user: "dashboard or app", automation: "automation", remote: "switch or remote" },
        move: (cause, what) => `Moved by hand${cause ? ` (${cause})` : ""}: ${what}`,
        movePosition: (from, to, awning) => `${from} → ${to} % ${awning ? "out" : "open"}`,
        moveAt: (pct, awning) => `at ${pct} % ${awning ? "out" : "open"}`,
        moveSlats: (from, to) => `slats ${from} → ${to} %`,
        outcomes: {
          hold_ended: "Raised: the hold ended, the rules decide again",
          override_started: (until) => `Manual override${until ? ` until ${until}` : ""}`,
          during_hold: "Held anyway: no manual override needed",
          override_on: "Manual override was already on",
          mode_manual: "Mode manual: the rules send nothing anyway",
          protected: "During wind or rain protection: not counted",
          ignored: "Manual moves are set to be ignored",
          test: "During a test: not counted",
          below_minimum: "Less than the minimum change: no manual override",
        },
        sentBack: "sent back within the position limits",
        mode: (mode) => `Mode: ${mode}`,
        cover: (state, awning) => `${awning ? "Awning" : "Blind"}: ${state}`,
        empty: (hours) => `Nothing in the last ${hours} hours.`,
        emptyDay: "Nothing on this day.",
        yesterday: "yesterday",
      },
      timelinePickerName: "Shade Control timeline",
      timelinePickerDescription:
        "Today for one blind: its target, the sunshine, the clear-sky sun with the rest of the day as forecast, and its position with each move by hand.",
      when: "When",
      to: "Target",
      state: "State",
      always: "always",
      words: {
        and: "and",
        or: "or",
        not: "not",
        above: "above",
        below: "below",
        after: "after",
        before: "before",
        sunrise: "sunrise",
        sunset: "sunset",
        is: "is",
        in: "in",
        template: "template",
        mode: "Mode",
        wait: (m) => `after ${m} min`,
        waitWhile: "only while",
        keep: (m) => `keeps ${m} min`,
        keepWhile: "only while",
        blindDelays: "the blind's shade and open delay",
        latch: "until raised by hand",
        weekdays: { mon: "Mon", tue: "Tue", wed: "Wed", thu: "Thu", fri: "Fri", sat: "Sat", sun: "Sun" },
        condition: (name) => `${name} condition`,
      },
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
    seasonSelect: "Saison",
    byHand: (automatic) => `von Hand gesetzt, der Sensor sagt: ${automatic}`,
    byHandNoSensor: "von Hand gesetzt",
    resendAll: "Alle erneut senden",
    several: "Mehrere Storen zusammen",
    allBlinds: "Alle Storen",
    facades: { N: "Nordfassade", E: "Ostfassade", S: "Südfassade", W: "Westfassade" },
    open: "Öffnen",
    stop: "Stopp",
    close: "Schliessen",
    inputs: "Worauf die Regeln schauen",
    sunInputs: "Sonne an jedem Fenster und jeder Markise",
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
    reason: "Grund",
    pending: "Ausstehend bis",
    lastCommand: "Letzter Befehl",
    simulated: "simuliert",
    tilt: "Lamellen",
    sunshine: "Sonnenschein",
    clearSky: "Klarer Himmel",
    position: "Position",
    handMoveHint: "Markierungen: Bewegungen von Hand. Für Details anklicken.",
    logbook: "Logbuch",
    resend: "Erneut senden",
    behind: "Sensoren für Saison und Schutz",
    sensor: "Sensor",
    threshold: (on, off) => `an ab ${on}, aus unter ${off}`,
    rows: "Zeilen",
    inUse: "Markiert, Zeile fett: von einer Zeile verwendet, die jetzt für einen Store aktiv ist.",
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
    phrases: [
      // The default list's row names (stored in English)
      ["Wind protection", "Windschutz"],
      ["Rain protection", "Regenschutz"],
      ["Master switch off", "Automatik aus"],
      ["Manual override", "Manuelle Übersteuerung"],
      ["Mode is manual", "Modus ist manuell"],
      ["Mode is open, closed or shade", "Modus ist offen, geschlossen oder beschatten"],
      ["Dry after rain", "Trocknen nach Regen"],
      ["Heat: close fully", "Hitze: ganz schliessen"],
      ["Nobody home: awnings in", "Niemand zuhause: Markisen ein"],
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
      open_limit_awning_sensor: "Öffnungsgrenze mit Markise",
      extension_sensor: "Ausfahren",
      valance_sensor: "Volant",
      valance_cover: "Volant-Antrieb",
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
      valanceUp: "Volant oben",
      valanceDown: "Volant unten",
      valanceAt: (pct) => `Volant ${pct} % unten`,
      raiseValance: "Volant hochfahren",
      lowerValance: "Volant herunterfahren",
      sunUntil: (time) => `Sonne jetzt, bis ${time}`,
      sunNext: (time) => `Nächste Sonne ${time}`,
      sunOn: "Sonne jetzt",
      sunOff: "Keine Sonne jetzt",
      sunDay: (periods) => `Sonne möglich heute: ${periods || "keine"}`,
      showView: "Aussicht aus dem Fenster",
      enlargeView: "Aussicht vergrössern",
      tomorrow: "morgen",
      ignoreAwning: "Markise ignorieren",
      overrideBy: (cause, until) => `Von Hand bewegt (${cause}): manuelle Übersteuerung${until}`,
      overrideMove: (move, until) => `${move}. Manuelle Übersteuerung${until}`,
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
      whyTitle: (name, target) => `${name}: warum ${target}?`,
      today: "Heute",
      forecast: "Die Sonne bei klarem Himmel nach jetzt ist die Vorhersage.",
      notChecked: "nicht geprüft",
      whyPickerName: "Shade Control Warum",
      whyPickerDescription:
        "Warum ein Store sein Ziel hat: jede Regelzeile mit ihrem Zustand, der Grund, der letzte Befehl und die Eingänge.",
      controllerRules: "Regeln der Steuerung",
      blindRules: (awning) => (awning ? "Regeln der Markise" : "Regeln des Stores"),
      controllerRulesHint:
        "Drücke ⚙ neben «Shade control» zuoberst: es öffnet bei den Regeln (innert 2 Minuten, einmal).",
      blindRulesHint: (name) => `Drücke ⚙ neben «${name}»: es öffnet bei seinen Regeln (innert 2 Minuten, einmal).`,
      inputsPickerName: "Shade Control Regel-Eingänge",
      inputsPickerDescription: "Worauf die Regeln schauen: jede Entität in den Regelbedingungen mit ihrem Zustand und den Zeilen, die sie verwenden.",
      noInputs: "Die Regeln schauen auf keine Entitäten.",
      sensorsPickerName: "Shade Control Sensoren",
      sensorsPickerDescription: "Die Sensoren hinter Beschattungs- und Hitzesaison, Wind- und Regenschutz, mit den Schwellen.",
      yesterdayTitle: "Gestern",
      previousDay: "Vorheriger Tag",
      nextDay: "Nächster Tag",
      pickDay: "Tag wählen",
      logPickerName: "Shade Control Protokoll",
      logPickerDescription:
        "Was mit einem Store geschah: Zieländerungen mit Zeile und Grund, gesendete Befehle, Handbewegungen, Moduswechsel und Bewegungen. Ein Klick öffnet die Entität.",
      log: {
        target: (state, rule) => (rule ? `Ziel ${state} (${rule})` : `Ziel ${state}`),
        sent: (command) => `Gesendet: ${command}`,
        override: (cause, until) => `Von Hand bewegt${cause ? ` (${cause})` : ""}: manuelle Übersteuerung${until ? ` bis ${until}` : ""}`,
        nextTarget: "zur nächsten Zieländerung",
        overrideEnd: "Manuelle Übersteuerung beendet",
        causes: { user: "Dashboard oder App", automation: "Automation", remote: "Schalter oder Fernbedienung" },
        move: (cause, what) => `Von Hand bewegt${cause ? ` (${cause})` : ""}: ${what}`,
        movePosition: (from, to, awning) => `${from} → ${to} % ${awning ? "ausgefahren" : "offen"}`,
        moveAt: (pct, awning) => `bei ${pct} % ${awning ? "ausgefahren" : "offen"}`,
        moveSlats: (from, to) => `Lamellen ${from} → ${to} %`,
        outcomes: {
          hold_ended: "Hochgefahren: Halten beendet, die Regeln entscheiden wieder",
          override_started: (until) => `Manuelle Übersteuerung${until ? ` bis ${until}` : ""}`,
          during_hold: "Ohnehin gehalten: keine manuelle Übersteuerung nötig",
          override_on: "Manuelle Übersteuerung war schon aktiv",
          mode_manual: "Modus manuell: die Regeln senden ohnehin nichts",
          protected: "Während Wind- oder Regenschutz: zählt nicht",
          ignored: "Manuelle Bewegungen werden ignoriert (Einstellung)",
          test: "Während eines Tests: zählt nicht",
          below_minimum: "Weniger als die Mindeständerung: keine manuelle Übersteuerung",
        },
        sentBack: "zurück in die Positionsgrenzen gesendet",
        mode: (mode) => `Modus: ${mode}`,
        cover: (state, awning) => `${awning ? "Markise" : "Store"}: ${state}`,
        empty: (hours) => `Nichts in den letzten ${hours} Stunden.`,
        emptyDay: "Nichts an diesem Tag.",
        yesterday: "gestern",
      },
      timelinePickerName: "Shade Control Tagesverlauf",
      timelinePickerDescription:
        "Heute für einen Store: sein Ziel, der Sonnenschein, die Sonne bei klarem Himmel mit dem Rest des Tages als Vorhersage, und seine Position mit jeder Bewegung von Hand.",
      when: "Wann",
      to: "Ziel",
      state: "Zustand",
      always: "immer",
      words: {
        and: "und",
        or: "oder",
        not: "nicht",
        above: "über",
        below: "unter",
        after: "nach",
        before: "vor",
        sunrise: "Sonnenaufgang",
        sunset: "Sonnenuntergang",
        is: "ist",
        in: "in",
        template: "Template",
        mode: "Modus",
        wait: (m) => `nach ${m} Min.`,
        waitWhile: "nur solange",
        keep: (m) => `hält ${m} Min.`,
        keepWhile: "nur solange",
        blindDelays: "Beschattungs- und Öffnungsverzögerung des Stores",
        latch: "bis von Hand hochgefahren",
        weekdays: { mon: "Mo", tue: "Di", wed: "Mi", thu: "Do", fri: "Fr", sat: "Sa", sun: "So" },
        condition: (name) => `Bedingung ${name}`,
      },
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
  "switch.ignore_awning": "ignoreAwning",
};
export const CONTROLLER_ROLES = {
  "switch.automation": "automation",
  "binary_sensor.wind_protection": "wind",
  "binary_sensor.rain_protection": "rain",
  "binary_sensor.shading_season": "season",
  "binary_sensor.hot_season": "hot",
  "select.season": "seasonSelect",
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
 * The clear-sky periods of several Clear-sky sun sensors together (sun on
 * any of them), from their periods_today and, with tomorrow, also
 * periods_tomorrow: [{ from, to }] in ms, sorted, overlaps merged.
 */
export function mergedPeriods(hass, ids, tomorrow = false) {
  const list = [];
  for (const id of ids ?? []) {
    const attributes = hass.states?.[id]?.attributes ?? {};
    for (const key of tomorrow ? ["periods_today", "periods_tomorrow"] : ["periods_today"]) {
      for (const p of Array.isArray(attributes[key]) ? attributes[key] : []) {
        const from = Date.parse(p.start);
        const to = Date.parse(p.end);
        if (from < to) list.push({ from, to });
      }
    }
  }
  return mergeIntervals(list);
}

/** Intervals [{ from, to }] sorted, overlapping or touching ones joined. */
export function mergeIntervals(list) {
  const merged = [];
  for (const p of [...list].sort((a, b) => a.from - b.from)) {
    const last = merged[merged.length - 1];
    if (last && p.from <= last.to) last.to = Math.max(last.to, p.to);
    else merged.push({ from: p.from, to: p.to });
  }
  return merged;
}

/**
 * The controller's entities, and the blinds and awnings: each with its
 * name, kind, area and floor (its device's), its entities by role, its sun
 * sensor (from the target sensor's inputs) and, if one of the inputs is a
 * sun_exposure window's, the window's orientation, clear-sky sensors and
 * view; for an awning that follows a sun_exposure awning, no view but
 * targets: the Clear-sky sun sensors of the windows and areas it shades,
 * and where the awning is along the house (awningEntities). Only enabled
 * entities.
 */
export function collect(entities, hass, windowEntities, awningEntities = null) {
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
    // An awning's motorised valance, for its own controls on the card
    blind.valance = (blind.awning && inputs.valance_cover) || null;
    // Its sun_exposure awning (awnings add-on): the Clear-sky extension it
    // follows, for sun_exposure's awning card. An awning with another shade
    // action (a fixed position) follows none: then the one whose cover it is
    const extension = inputs.extension_sensor;
    const own = [blind.cover, hass.states?.[blind.cover]?.attributes?.original];
    blind.sunAwning =
      (typeof extension === "string" &&
        entities.some(
          (e) =>
            e.entity_id === extension &&
            e.platform === "sun_exposure" &&
            e.unique_id?.startsWith("awning_")
        ) &&
        extension) ||
      (blind.awning &&
        entities.find(
          (e) =>
            e.platform === "sun_exposure" &&
            e.unique_id?.startsWith("awning_") &&
            e.translation_key === "clear_sky_extension" &&
            own.includes(hass.states?.[e.entity_id]?.attributes?.cover)
        )?.entity_id) ||
      null;
    // The window: from the sun sensor, else from the other inputs that can
    // be a window's (a blind may have a sun sensor of its own, such as a
    // lux sensor, and still use its window's profile angle or open limit)
    let window = null;
    for (const key of WINDOW_INPUTS) {
      if (window || !windowEntities || typeof inputs[key] !== "string") continue;
      window = windowEntities(inputs[key], entities, hass);
    }
    blind.orientation = window?.orientation ?? null;
    // Placed on a facade (sun_exposure's awnings add-on): the facade's
    // orientation and how far along the house, for the order
    blind.facing = window?.facing ?? null;
    blind.along = window?.along ?? null;
    blind.clearSky = window?.clearSky ?? null;
    blind.sunshine = window?.sunshine ?? null;
    blind.sunUntil = window?.until ?? null;
    blind.sunNext = window?.next ?? null;
    // The view out of the window (its picture, an image entity)
    blind.view = window?.view || window?.wide || null;
    // An awning that follows a sun_exposure awning shades several windows
    // and areas: no one window's view (sun_exposure's awning card shows the
    // awning), and the clear-sky sun of all its targets together
    blind.targets = null;
    const sunAwning = blind.sunAwning && awningEntities?.(blind.sunAwning, entities, hass);
    if (sunAwning) {
      blind.view = null;
      blind.targets = sunAwning.clearSky;
      // Where the awning itself is along the house (its facade), for the order
      if (typeof sunAwning.facing === "number" && typeof sunAwning.along === "number") {
        blind.facing = sunAwning.facing;
        blind.along = sunAwning.along;
        blind.orientation = blind.orientation ?? sunAwning.facing;
      }
    }
    // The window's calendar of clear-sky sun (today's periods, ahead too)
    blind.clearSkyCalendar =
      (window?.entryId &&
        entities.find(
          (e) =>
            e.platform === "sun_exposure" &&
            e.config_entry_id === window.entryId &&
            e.entity_id.startsWith("calendar.") &&
            e.translation_key === "clear_sky_sun" &&
            !e.disabled_by
        )?.entity_id) ||
      null;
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
        collect(
          entities,
          hass,
          sun?.windowEntities?.bind(sun) ?? null,
          sun?.awningEntities?.bind(sun) ?? null
        )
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

/** The time zone for times: the server's if the user chose it, else the browser's. */
export function timeZone(hass) {
  return hass.locale?.time_zone === "server" ? hass.config?.time_zone : undefined;
}

/**
 * The clock the user chose in their profile, as Intl's hourCycle: 24 h, 12 h,
 * the browser's ("system"), or the language's (undefined, as HA does).
 */
export function hourCycle(hass) {
  const format = hass.locale?.time_format;
  if (format === "24") return "h23";
  if (format === "12") return "h12";
  if (format === "system") {
    return new Date(2023, 0, 1, 22).toLocaleTimeString().includes("10") ? "h12" : "h23";
  }
  return undefined;
}

/** A time as HH:MM in the user's time zone (or the server's) and clock. */
export function formatTime(hass, date) {
  const zone = timeZone(hass);
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: hourCycle(hass),
    timeZone: zone,
  }).format(date);
}

/** The day of a date in the time zone formatTime uses, as YYYY-MM-DD. */
export function dayOf(hass, date) {
  const zone = timeZone(hass);
  return new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(date);
}

/** Text for HTML, with &, <, >, " and ' escaped. */
export function escape(text) {
  return String(text ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

/**
 * Put new HTML into `node` by changing only what differs from what it
 * shows, so elements that stay (icons, buttons) aren't made again: a
 * cover reports its position every second or so while it moves, and
 * building the card anew each time makes it flicker.
 */
export function patch(node, html) {
  const fresh = document.createElement("template");
  fresh.innerHTML = html;
  patchChildren(node, fresh.content);
}

function patchChildren(old, fresh) {
  const wanted = [...fresh.childNodes];
  wanted.forEach((want, i) => {
    const have = old.childNodes[i];
    if (!have) old.appendChild(want);
    else if (have.nodeType !== want.nodeType || have.nodeName !== want.nodeName) old.replaceChild(want, have);
    else if (have.nodeType !== Node.ELEMENT_NODE) {
      if (have.nodeValue !== want.nodeValue) have.nodeValue = want.nodeValue;
    } else {
      for (const { name } of [...have.attributes]) if (!want.hasAttribute(name)) have.removeAttribute(name);
      for (const { name, value } of [...want.attributes]) {
        if (have.getAttribute(name) !== value) have.setAttribute(name, value);
      }
      // A slider's value is a property once it has been moved
      if (have instanceof HTMLInputElement && have.value !== want.value) have.value = want.value;
      // Home Assistant's own elements (ha-icon) fill themselves: only their
      // attributes, unless the new HTML puts something in them (ha-card)
      if (!have.localName.includes("-") || want.hasChildNodes()) patchChildren(have, want);
    }
  });
  while (old.childNodes.length > wanted.length) old.lastChild.remove();
}

/** An event for Home Assistant's frontend (hass-more-info, config-changed…). */
export function fire(node, type, detail) {
  node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}

/** The colour of a target (an awning's open is in, as closed). */
export const TARGET_COLOURS = {
  open: "#2563eb",
  closed: "#6b7280",
  shade: "#d97706",
  protected: "#7c3aed",
  hold: "#64748b",
};

export function targetColour(state, awning = false) {
  let key = String(state ?? "").replace(/_simulation$/, "");
  if (awning && key === "open") key = "closed";
  return TARGET_COLOURS[key] ?? TARGET_COLOURS.hold;
}

/**
 * A reason in the user's language: its start, then its parts (as the why()
 * macro of the markdown cards does).
 */
export function translateReason(text, t) {
  let out = String(text ?? "");
  const starts = t.reasons.filter(([a]) => !a.startsWith(")") && !a.startsWith(" "));
  const start = starts.find(([a]) => out.startsWith(a));
  if (start) out = start[1] + out.slice(start[0].length);
  const parts = [...t.phrases, ...t.reasons.filter(([a]) => a.startsWith(")") || a.startsWith(" "))];
  for (const [a, b] of parts.sort((x, y) => y[0].length - x[0].length)) {
    out = out.split(a).join(b);
  }
  return out;
}

/** The last command (a list: target, then its details), first word translated. */
export function translateCommand(command, t) {
  const words = Array.isArray(command) ? command : [command];
  return [t.commands[words[0]] ?? words[0], ...words.slice(1)].join(" ");
}

/**
 * One line of a target sensor's trace ("7. Heat: close fully: active (…)"):
 * { number, name, state, active }, the state being what follows the row's
 * name (active, inactive, entering…, leaving…), with anything after it.
 */
/**
 * A move by hand (the override sensor's last_move attribute) in words:
 * { text, outcome }. text: who and from where to where; outcome: what it
 * led to (until: the override's end, for an override it started).
 */
export function describeMove(move, t, { awning = false, cover = null, hass = null, until = "" } = {}) {
  const log = t.card.log;
  const from = move.from ?? {};
  const to = move.to ?? {};
  const parts = [];
  const known = (v) => v !== null && v !== undefined;
  if (known(from.position) && known(to.position) && from.position !== to.position) {
    parts.push(log.movePosition(from.position, to.position, awning));
  }
  if (known(from.tilt) && known(to.tilt) && from.tilt !== to.tilt) {
    parts.push(log.moveSlats(from.tilt, to.tilt));
    if (known(to.position) && from.position === to.position) parts.push(log.moveAt(to.position, awning));
  }
  if (!parts.length) {
    const state = (s) => (cover && hass?.states[cover] ? hass.formatEntityState(hass.states[cover], s) : s);
    parts.push(`${state(from.state)} → ${state(to.state)}`);
  }
  const cause = log.causes[move.cause] ?? move.cause ?? "";
  const named = log.outcomes[move.outcome];
  let outcome = typeof named === "function" ? named(until) : named ?? "";
  if (move.sent_back) outcome = outcome ? `${outcome} · ${log.sentBack}` : log.sentBack;
  return { text: log.move(cause, parts.join(", ")), outcome };
}

export function parseTrace(line) {
  const text = String(line ?? "");
  const match = /^(\d+)\. (.*?): ((?:active|inactive|entering|leaving)\b.*)$/.exec(text);
  if (!match) {
    const [number, ...rest] = text.split(". ");
    return { number, name: rest.join(". ") || text, state: "", active: false };
  }
  const [, number, name, state] = match;
  return { number, name, state, active: !state.startsWith("inactive") };
}

/** Midnight today in the time zone formatTime uses, as a Date. */
export function startOfDay(hass, now = new Date()) {
  const guess = Date.parse(`${dayOf(hass, now)}T00:00:00Z`);
  // The zone's time at UTC midnight is its offset (24-hour, whatever the language)
  const [hours, minutes] = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: timeZone(hass),
  })
    .format(new Date(guess))
    .split(":")
    .map(Number);
  let offset = hours * 60 + minutes;
  if (offset > 12 * 60) offset -= 24 * 60;
  return new Date(guess - offset * 60000);
}

/** [{ state, from, to }] from a history list (compressed states). */
export function periods(list, from, to) {
  const out = [];
  const entries = (list ?? [])
    .map((e) => ({ state: e.s, at: (e.lu ?? e.lc ?? 0) * 1000 }))
    .sort((a, b) => a.at - b.at);
  entries.forEach((e, i) => {
    const start = Math.max(e.at, from);
    const end = Math.min(i + 1 < entries.length ? entries[i + 1].at : to, to);
    if (end > start) out.push({ state: e.state, from: start, to: end });
  });
  return out;
}

/**
 * The hours of daylight today, for a bar: the whole hours around sunrise
 * and sunset, [from, to] in ms. From sun.sun, whose next rising or setting
 * is tomorrow's once today's is past: a day earlier is today's, to a few
 * minutes. 6 to 20 h without it, or where the sun doesn't rise or set today.
 */
export function daylightToday(hass) {
  const hour = 3600000;
  const day = startOfDay(hass).getTime();
  const end = nextDay(hass, day);
  const attributes = hass.states["sun.sun"]?.attributes ?? {};
  const [rise, set] = [attributes.next_rising, attributes.next_setting].map((next) => {
    const at = Date.parse(next);
    return at >= end ? at - 24 * hour : at;
  });
  if (!(rise >= day && set <= end && rise < set)) return [day + 6 * hour, day + 20 * hour];
  return [day + Math.floor((rise - day) / hour) * hour, day + Math.ceil((set - day) / hour) * hour];
}

/**
 * shade_control's own translations of the options flow (blind conditions,
 * targets, modes, shade actions), as a function of a key below
 * component.shade_control.selector (and the values for its placeholders);
 * loaded once per language.
 */
const selectorTexts = new Map();
export function loadSelectorTexts(hass) {
  const language = hass.language;
  if (!selectorTexts.has(language)) {
    const prefix = `component.${DOMAIN}.selector.`;
    selectorTexts.set(
      language,
      (hass.loadBackendTranslation?.("selector", DOMAIN) ?? Promise.resolve(null))
        .then((localize) => (key, values) => (localize ? localize(prefix + key, values) : "") || "")
        .catch(() => () => "")
    );
  }
  return selectorTexts.get(language);
}

/** Text of an option, without its explanation: "Hold (send nothing)" → "Hold". */
function option(selector, group, value) {
  return (selector(`${group}.options.${value}`) || value).split(" (")[0];
}

/** An entity's name, or its ID. */
function entityName(hass, entityId) {
  return (
    hass.states[entityId]?.attributes?.friendly_name ||
    hass.entities?.[entityId]?.name ||
    entityId
  );
}

/** One Home Assistant condition (or a list of them, ANDed) in words. */
export function describeCondition(condition, hass, t) {
  const w = t.card.words;
  if (Array.isArray(condition)) {
    return condition.map((c) => describeCondition(c, hass, t)).join(` ${w.and} `);
  }
  if (typeof condition === "string") return w.template;
  if (!condition || typeof condition !== "object") return String(condition ?? "");
  const list = (value) => (Array.isArray(value) ? value : value == null ? [] : [value]);
  const group = (items, word) => {
    const parts = list(items).map((c) => describeCondition(c, hass, t));
    return parts.length > 1 ? `(${parts.join(` ${word} `)})` : parts[0] ?? "";
  };
  const names = (ids) => list(ids).map((e) => entityName(hass, e)).join(", ");
  const time = (value) =>
    typeof value === "string" && value.includes(".") ? entityName(hass, value) : String(value).slice(0, 5);
  switch (condition.condition) {
    case "and":
      return group(condition.conditions, w.and);
    case "or":
      return group(condition.conditions, w.or);
    case "not":
      return `${w.not} ${group(condition.conditions, w.or)}`;
    case "state": {
      const entities = list(condition.entity_id);
      const states = list(condition.state).map((value) => {
        const state = hass.states[entities[0]];
        return condition.attribute || !state ? String(value) : hass.formatEntityState(state, String(value));
      });
      const attribute = condition.attribute ? ` (${condition.attribute})` : "";
      return `${names(entities)}${attribute} ${w.is} ${states.join(` ${w.or} `)}`;
    }
    case "numeric_state": {
      const attribute = condition.attribute ? ` (${condition.attribute})` : "";
      const bounds = [];
      const bound = (value) => (typeof value === "string" && value.includes(".") ? entityName(hass, value) : value);
      if (condition.above != null) bounds.push(`${w.above} ${bound(condition.above)}`);
      if (condition.below != null) bounds.push(`${w.below} ${bound(condition.below)}`);
      return `${names(condition.entity_id)}${attribute} ${bounds.join(` ${w.and} `)}`;
    }
    case "time": {
      const parts = [];
      if (condition.after != null) parts.push(`${w.after} ${time(condition.after)}`);
      if (condition.before != null) parts.push(`${w.before} ${time(condition.before)}`);
      const days = list(condition.weekday).map((d) => w.weekdays[d] ?? d);
      if (days.length) parts.push(days.join(", "));
      return parts.join(", ");
    }
    case "sun": {
      const parts = [];
      for (const key of ["after", "before"]) {
        if (!condition[key]) continue;
        const offset = condition[`${key}_offset`];
        const shown = offset && !/^-?0+(:0+)*$/.test(String(offset)) ? ` ${String(offset).startsWith("-") ? "" : "+"}${offset}` : "";
        parts.push(`${w[key]} ${w[condition[key]] ?? condition[key]}${shown}`);
      }
      return parts.join(` ${w.and} `);
    }
    case "zone":
      return `${names(condition.entity_id)} ${w.in} ${names(condition.zone)}`;
    case "template":
      return w.template;
    default:
      return w.condition(condition.condition ?? "?");
  }
}

/**
 * A row of the rule list in words: when it applies (blind conditions,
 * modes, conditions; then its wait and keep) and its target (with its own
 * shade action). selector: loadSelectorTexts()'s function.
 */
export function describeRow(row, hass, t, selector) {
  const w = t.card.words;
  const when = [
    ...(row.blind_conditions ?? []).map((c) => selector(`blind_condition.options.${c}`) || c),
    ...(row.modes?.length
      ? [`${w.mode} ${row.modes.map((m) => option(selector, "mode", m)).join(` ${w.or} `)}`]
      : []),
    ...(row.conditions?.length ? [describeCondition(row.conditions, hass, t)] : []),
  ];
  const timing = [];
  if (row.blind_delays) timing.push(w.blindDelays);
  else {
    if (row.wait) {
      const only = row.wait_while?.length ? ` (${w.waitWhile} ${describeCondition(row.wait_while, hass, t)})` : "";
      timing.push(w.wait(row.wait) + only);
    }
    if (row.keep) {
      const only = row.keep_while?.length ? ` (${w.keepWhile} ${describeCondition(row.keep_while, hass, t)})` : "";
      timing.push(w.keep(row.keep) + only);
    }
  }
  if (row.keep_until_raised) timing.push(w.latch);
  let target = option(selector, "target", row.target ?? "hold");
  const action = row.target === "shade" ? describeAction(row.shade_action, selector) : "";
  if (action) target += ` (${action})`;
  return { when: when.join(` ${w.and} `) || t.card.always, timing: timing.join(", "), target };
}

/** A row's own shade action, as the options flow's rule labels say it. */
function describeAction(action, selector) {
  if (!action) return "";
  // Home Assistant fills in the values ({position} …)
  const text = (key, values = {}) => selector(`rule_label.options.${key}`, values) || key;
  const parts = [];
  const blind = action.shade_action;
  if (blind === "position") parts.push(text("position", { position: action.shade_position ?? "?" }));
  else if (blind === "tilt") {
    const lift = [];
    if (action.lift_mode === "open_limit") lift.push(text("lift_open_limit"));
    if (action.tilt_mode === "block_sun") lift.push(text("tilt_block_sun"));
    if (!lift.length) lift.push(text("lift_tilt", { lift: action.shade_position ?? "?", tilt: action.shade_tilt ?? "?" }));
    parts.push(lift.join(", "));
  } else if (blind) parts.push(option(selector, "shade_action", blind));
  const awning = action.awning_action;
  if (awning === "position") parts.push(text("awnings", { action: text("position", { position: action.awning_position ?? "?" }) }));
  else if (awning) parts.push(text("awnings", { action: option(selector, "awning_action", awning) }));
  if (action.ignore_awning) parts.push(text("ignore_awning"));
  return parts.join("; ");
}

/** Go to a page of Home Assistant's frontend, as its own links do. */
export function navigate(path, replace = false) {
  if (replace) history.replaceState(null, "", path);
  else history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace } }));
}

/** The first element under root, through shadow roots, that matches. */
function deepFind(root, match) {
  for (const el of root.querySelectorAll("*")) {
    if (match(el)) return el;
    if (el.shadowRoot) {
      const found = deepFind(el.shadowRoot, match);
      if (found) return found;
    }
  }
  return null;
}

/** What find returns, once it returns something (null after timeout ms). */
async function waitFor(find, timeout) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const found = find();
    if (found) return found;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  return null;
}

// How long to wait for the integration's page and its button
const PAGE_WAIT = 8000;
// How long Home Assistant takes to step back in the history as a dialog closes
const CLOSE_WAIT = 400;

/**
 * Open the rules of the controller (controller) or of the blind of
 * entityId in Home Assistant's flow dialog. A card can't open that dialog
 * (it loads only on the settings pages, and no URL starts an options or
 * reconfigure flow), so: mark the flow to start at the rules
 * (shade_control/edit_rules), go to the integration's page, press the
 * controller's or the blind's ⚙ there, and come back once the dialog is
 * closed. If the button isn't found (Home Assistant changed its page), a
 * hint says which to press.
 */
export async function openRules(node, hass, entityId, controller, name) {
  const t = texts(hass);
  const { entry_id: entryId, subentry_id: subentryId } = await hass.callWS({
    type: "shade_control/edit_rules",
    entity_id: entityId,
    controller,
  });
  const back = location.pathname + location.search + location.hash;
  const page = `/config/integrations/integration/${DOMAIN}`;
  // On Home Assistant's root: once the page changed, the card is gone
  const hint = () =>
    fire(document.querySelector("home-assistant") ?? node, "hass-notification", {
      message: controller ? t.card.controllerRulesHint : t.card.blindRulesHint(name),
      duration: 15000,
    });
  navigate(`${page}?config_entry=${encodeURIComponent(entryId)}`);
  const button = await waitFor(() => {
    const row = deepFind(
      document,
      (el) => el.localName === "ha-config-entry-row" && el.dataset.entryId === entryId
    );
    if (!row?.shadowRoot) return null;
    if (!subentryId) return row.shadowRoot.querySelector("ha-row-item > ha-icon-button[slot=end]");
    const sub = [...row.shadowRoot.querySelectorAll("ha-config-sub-entry-row")].find(
      (el) => (el.data?.subEntry ?? el.subEntry)?.subentry_id === subentryId
    );
    return sub?.shadowRoot?.querySelector("ha-icon-button[slot=end]") ?? null;
  }, PAGE_WAIT);
  if (!button) {
    console.warn("shade_control: the button to open the rules wasn't found");
    hint();
    return;
  }
  const closed = async (ev) => {
    if (ev.detail?.dialog !== "dialog-data-entry-flow") return;
    window.removeEventListener("dialog-closed", closed);
    // Home Assistant's dialogs step back in the history as they close:
    // after that, back to where the button was (unless the user went
    // elsewhere meanwhile)
    await new Promise((resolve) => setTimeout(resolve, CLOSE_WAIT));
    if (location.pathname !== page) return;
    history.back();
    await new Promise((resolve) => setTimeout(resolve, CLOSE_WAIT));
    if (location.pathname === page) navigate(back);
  };
  window.addEventListener("dialog-closed", closed);
  button.click();
}

/** The tiles of the inputs and sensors cards: name and state, a line below. */
export const TILE_STYLE = `
  ha-card { padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }
  h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--primary-text-color); }
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; }
  .tile { display: flex; flex-direction: column; gap: 3px; padding: 10px 12px; border-radius: 10px;
    border: 1px solid var(--divider-color); cursor: pointer; font-size: 13px;
    color: var(--primary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 4%, transparent); }
  .tile:hover { filter: brightness(0.97); }
  .tile.on { background: color-mix(in srgb, var(--tile-colour, #d97706) 10%, transparent);
    border-color: color-mix(in srgb, var(--tile-colour, #d97706) 45%, transparent); }
  .top { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  .name { font-size: 14px; font-weight: 600; min-width: 0; overflow-wrap: anywhere; }
  .state { font-size: 14px; font-weight: 600; white-space: nowrap; }
  .sub { font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .sub strong { color: var(--primary-text-color); }
  .note { font-size: 12px; color: var(--secondary-text-color); }
`;

/** Enter or Space on an element with role button acts as a click. */
export function onEnter(root, handler) {
  root.addEventListener("keydown", (ev) => {
    if ((ev.key === "Enter" || ev.key === " ") && ev.target.closest?.("[role=button]")) {
      ev.preventDefault();
      handler(ev);
    }
  });
}

// The day the timeline and log cards of a blind show (key: the blind's
// cover), as its midnight in ms; none: today. Shared, so both switch
// together; it lasts until the page is loaded again.
const shownDays = new Map();
const dayChanges = new EventTarget();

/** The midnight of the day shown for key (today's if none or not past). */
export function dayShown(hass, key) {
  const today = startOfDay(hass).getTime();
  const day = shownDays.get(key);
  return day != null && day < today ? day : today;
}

/** Show this day (midnight in ms; null: today) in the cards of key. */
export function showDay(key, day) {
  if (day == null) shownDays.delete(key);
  else shownDays.set(key, day);
  dayChanges.dispatchEvent(new CustomEvent("day", { detail: key }));
}

/** handler(key) whenever the day of a key changes; returns the unsubscribe. */
export function onDayChange(handler) {
  const listener = (ev) => handler(ev.detail);
  dayChanges.addEventListener("day", listener);
  return () => dayChanges.removeEventListener("day", listener);
}

/** The midnight after the day of midnight day (23 to 25 hours later). */
export function nextDay(hass, day) {
  return startOfDay(hass, new Date(day + 36 * 3600 * 1000)).getTime();
}

/** The midnight before the day of midnight day. */
export function previousDay(hass, day) {
  return startOfDay(hass, new Date(day - 12 * 3600 * 1000)).getTime();
}

/** Today, Yesterday, else the weekday and date. */
export function dayLabel(hass, t, day) {
  const today = startOfDay(hass).getTime();
  if (day === today) return t.card.today;
  if (day === previousDay(hass, today)) return t.card.yesterdayTitle;
  return new Intl.DateTimeFormat(hass.locale?.language || hass.language || "en", {
    weekday: "short",
    day: "numeric",
    month: "numeric",
    timeZone: timeZone(hass),
  }).format(new Date(day + 12 * 3600 * 1000));
}

export const DAY_NAV_STYLE = `
  .days { display: flex; align-items: center; gap: 2px; }
  .days button { display: flex; align-items: center; justify-content: center; min-width: 32px;
    height: 32px; padding: 0 6px; border: none; border-radius: 8px; background: none;
    color: var(--primary-text-color); font: inherit; cursor: pointer; }
  .days button:hover:not(:disabled) { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  .days button:disabled { opacity: 0.3; cursor: default; }
  .days button.day { font-size: 16px; font-weight: 600; padding: 0 8px; }
  .days ha-icon { --mdc-icon-size: 20px; }
  .days input { position: absolute; width: 1px; height: 1px; opacity: 0; pointer-events: none; }
`;

/** ‹ day › (the day opens a date picker); handle with handleDayNav. */
export function dayNav(hass, t, day) {
  const today = startOfDay(hass).getTime();
  return `<div class="days">
    <button data-day="previous" aria-label="${escape(t.card.previousDay)}" title="${escape(t.card.previousDay)}">
      <ha-icon icon="mdi:chevron-left"></ha-icon></button>
    <button class="day" data-day="pick" title="${escape(t.card.pickDay)}">${escape(dayLabel(hass, t, day))}</button>
    <input type="date" data-day-input value="${dayOf(hass, new Date(day + 12 * 3600 * 1000))}"
      max="${dayOf(hass, new Date())}" tabindex="-1" aria-hidden="true">
    <button data-day="next" aria-label="${escape(t.card.nextDay)}" title="${escape(t.card.nextDay)}"
      ${day >= today ? "disabled" : ""}><ha-icon icon="mdi:chevron-right"></ha-icon></button>
  </div>`;
}

/** Clicks and the date picker of dayNav, in root (a shadow root): once. */
export function handleDayNav(root, getHass, key) {
  root.addEventListener("click", (ev) => {
    const action = ev.target.closest?.("[data-day]")?.dataset.day;
    if (!action) return;
    const hass = getHass();
    const day = dayShown(hass, key());
    const today = startOfDay(hass).getTime();
    if (action === "previous") showDay(key(), previousDay(hass, day));
    else if (action === "next") {
      const next = nextDay(hass, day);
      showDay(key(), next >= today ? null : next);
    } else if (action === "pick") {
      const input = root.querySelector("[data-day-input]");
      try {
        input.showPicker();
      } catch {
        input.focus();
      }
    }
  });
  root.addEventListener("change", (ev) => {
    if (!ev.target.matches?.("[data-day-input]") || !ev.target.value) return;
    const hass = getHass();
    // Noon UTC is on that date in nearly every time zone
    const day = startOfDay(hass, new Date(`${ev.target.value}T12:00:00Z`)).getTime();
    showDay(key(), day >= startOfDay(hass).getTime() ? null : day);
  });
}
