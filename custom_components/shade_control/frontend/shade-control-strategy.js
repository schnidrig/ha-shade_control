/**
 * Dashboard strategy: control and watch the blinds.
 *
 * Page "Blinds", for everyone in the house:
 *
 * - The house (shade-control-status-card.js): the master switch, wind
 *   and rain protection, the shading and hot seasons, Re-send all; while
 *   the master switch is off, a banner saying that it's a simulation, with
 *   a button that turns it on; while protection is on, until when.
 * - Several blinds at once (shade-control-groups-card.js): per group how
 *   many are open or closed, and open, stop and close, for all blinds,
 *   each floor (or area) and each facade that has blinds. The facade comes
 *   from the orientation of the blind's sun_exposure window, else from a
 *   label (the facades option). The commands go to the group cover, or
 *   the paced covers, so they are queued with the pause between them, and
 *   count as moves by hand.
 * - What the rules look at: the entities in the master switch's
 *   rule_inputs (presence, a holiday helper…), without the blinds' sun
 *   sensors, which are on the blinds' cards.
 * - One blind card per blind (shade-control-blind-card.js): the target
 *   and the row that set it, the sun at the window, the position with
 *   open, stop and close, the slats, the mode, the pause after a move by
 *   hand (with End) and any errors.
 *
 * Page "Awnings" (only if there are any), for everyone in the house:
 *
 * - The house, as on the Blinds page; while wind or rain protection is on,
 *   the banner says the awnings are in.
 * - Retract, stop and extend for all awnings (the groups card).
 * - One blind card per awning: it reaches out instead, and its mode
 *   offers manual, closed (in), shade (out) and auto (open retracts as
 *   closed does). An awning's mode and target have their own translation
 *   keys (awning_mode, awning_target), so they say in and out.
 *
 * Page "Decisions", for whoever looks after the rules: the house, the
 * sensors behind the seasons and protection, the rule inputs with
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

// The shared part and the cards, with this file's version (?v=…), so that
// browsers fetch them again after an update, as they do this file
const VERSION = new URL(import.meta.url).search;
const {
  collect,
  sunExposure,
  texts,
} = await import(`./shade-control-common.js${VERSION}`);
await Promise.all(
  ["blind", "groups", "status"].map((card) => import(`./shade-control-${card}-card.js${VERSION}`))
);

const DEFAULT_COLUMNS = 3;
const GROUP_BY = ["floor", "area", "none"];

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
 * The house in one card (shade-control-status-card.js): the master switch,
 * protection, seasons, Re-send all, and the banners for a simulation or
 * protection; on the Awnings page they say the awnings are in.
 */
function houseSection(columns, awnings = false) {
  return {
    type: "grid",
    column_span: columns,
    cards: [
      {
        type: "custom:shade-control-status-card",
        ...(awnings ? { awnings: true } : {}),
        grid_options: { columns: "full" },
      },
    ],
  };
}

/**
 * A row of the groups card: shade_control's group cover if it has exactly
 * these blinds, else the blinds' paced covers.
 */
function groupEntry(found, name, blinds, key, hass) {
  const cover = groupCover(found, key, blinds, hass);
  return cover ? { name, cover } : { name, covers: blinds.map((b) => b.cover) };
}

/**
 * All blinds, each group, each facade that has blinds: the groups card
 * (shade-control-groups-card.js).
 */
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
        type: "custom:shade-control-groups-card",
        title: t.several,
        groups: list.map(([name, group, key]) => groupEntry(found, name, group, key, hass)),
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

/** A blind's part of the paths of its own Decisions page. */
function blindSlug(blind) {
  return blind.cover.split(".")[1].replace(/_wrapper$/, "").replace(/_/g, "-");
}

/**
 * One blind or awning: the blind card (shade-control-blind-card.js). Its
 * name leads to the blind's own Decisions page.
 */
function blindCard(blind, decisionsPath) {
  return {
    type: "custom:shade-control-blind-card",
    blind: blind.cover,
    ...(decisionsPath
      ? { navigation_path: `${decisionsPath}-${blindSlug(blind)}` }
      : {}),
    grid_options: { columns: 12 },
  };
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
      ...group.blinds.map((blind) => blindCard(blind, decisionsPath)),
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
      houseSection(columns),
      severalSection(found, blinds, grouped, t, config, hass),
      inputsSection(found.controller, blinds, hass, t, config),
      ...blindSections(grouped, hass, t, columns, decisionsPath),
    ].filter(Boolean),
  };
}

function awningsView(found, hass, t, config, decisionsPath) {
  const columns = config.columns || DEFAULT_COLUMNS;
  const awnings = sortBlinds(
    found.blinds.filter((b) => b.awning),
    hass
  );
  if (!awnings.length) return null;
  return {
    title: t.awnings,
    path: "awnings",
    type: "sections",
    max_columns: columns,
    sections: [
      houseSection(columns, true),
      {
        type: "grid",
        column_span: columns,
        cards: [
          {
            type: "custom:shade-control-groups-card",
            groups: [groupEntry(found, t.allAwnings, awnings, "all_awnings", hass)],
            grid_options: { columns: "full" },
          },
        ],
      },
      {
        type: "grid",
        column_span: Math.min(awnings.length, columns),
        cards: awnings.map((awning) => blindCard(awning, decisionsPath)),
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
  const house = houseSection(columns);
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
