# Internals: dashboard

The details of the dashboard strategy and its cards (`dashboard.py`,
`frontend/`), for development. The user docs are in
[dashboard.md](dashboard.md); the rest of the details in
[internals.md](internals.md).

## Loading

A dashboard strategy, `custom:shade-control`, generated in the browser
from the registries and states, and the blind card. The integration
serves the `frontend` folder at `/shade_control/` and loads the strategy
with the frontend (`add_extra_js_url`), on every page, so the card works
on any dashboard without a resource. Its `?v=` is a hash of the folder's
`.js` files (the manifest's version doesn't change with an install from
a commit); the strategy loads the other files with the same `?v=`
(`import()` of `import.meta.url`'s query), so a browser never mixes old
and new files.

## Edit rules

*Edit rules* (the why card's *Controller rules* and *Blind's rules*,
admins only; `openRules` in the shared part): a card can't open Home
Assistant's flow dialogs (they load only on its settings pages, and no URL
starts an options or reconfigure flow). So the card calls the websocket
command `shade_control/edit_rules` (admin; `entity_id`: one of the
blind's entities, `controller`: true for the controller's rules), which
marks the config entry (or the blind's subentry) for `EDIT_RULES_TIME` (2
minutes) and returns `entry_id` and `subentry_id`. The card then goes to
`/config/integrations/integration/shade_control?config_entry=<entry_id>`,
waits (up to 8 s) for the button there and presses it: the controller's
⚙ (`ha-config-entry-row[data-entry-id]`, its `ha-row-item`'s
`ha-icon-button[slot=end]`) or the blind's (the
`ha-config-sub-entry-row` whose `data.subEntry.subentry_id` is the
blind's, its `ha-icon-button[slot=end]`). On `dialog-closed` of
`dialog-data-entry-flow` it waits for the dialog's own step back in the
history, steps back once more (to the page with the button) and, if
that didn't leave the integration's page, goes there; not if the user
went elsewhere meanwhile. These are Home Assistant's internals: if the
button isn't found, a hint says which ⚙ to press (the mark still holds).
The next options flow (`init`) or reconfigure flow of that blind takes
the mark (`take_edit_rules`, once) and starts at `rules`; the blind's
flow takes the stored values as the first three steps would unchanged
(`_take_basics`), so *Save* there stores the blind as it was (plus
`ignore_season: false`, as any save).

## The shared part and the cards

- `shade-control-common.js`: texts (English, German), the entity roles,
  finding the blinds, the controller and the group covers (`collect`),
  sun_exposure's strategy, and for the cards: the entity registry
  (`config/entity_registry/list`, which every user may read; fetched
  again when `hass.entities` changes), shared by all cards on a page,
  and the translation of shade_control's fixed English texts. Times
  (`formatTime`) follow the user's profile as HA's own do: language,
  time zone (local or server) and time format (24 h, 12 h, the
  browser's, or the language's).
- `shade-control-blind-card.js`: the blind card
  (`custom:shade-control-blind-card`; `blind`: the paced cover, `name`,
  `navigation_path`). In the card picker (`window.customCards`), with a
  stub config (the first blind) and an editor (`ha-form`: blind, name).
  Plain custom element, shadow DOM, HA's theme variables; it renders
  again only when one of its entities' states changes (not while the
  slat slider is dragged), and then changes only what differs
  (`patch`: a moving cover reports its position every second or so,
  and building the card anew each time made it flicker). It shows: the name (tap: `navigation_path`,
  else the target's dialog) and the target as a chip (coloured by
  target: open blue, closed and an awning's open grey, shade amber,
  protected violet, hold slate; dashed with the card while it's a
  `_simulation` state), the row from `rule` (translated); the sun line
  (icon by the sun sensor; with sun_exposure *Sun now, until* while
  the clear-sky sun (or Sunshine) is on, else *Next sun*, with
  "tomorrow" or the weekday, else on/off); the view out of a sun_exposure
  window (its `view` image, else `wide`; tap: the image's dialog; on a
  phone, `(max-width: 600px)` on the page, not the card's width, folded
  behind a row that unfolds it, so all cards on a page do the same);
  for a sun_exposure window a
  bar of today, as on sun_exposure's window card, over the whole hours
  around sunrise and sunset (from `sun.sun`): the *Clear-sky sun*'s
  `periods_today`, amber where the window's *Sunshine* was on (from the
  recorder; not the blind's own sun sensor, if it has another), pale
  where clouds kept the sun out, hatched ahead of now, with a line for
  now (moved every minute; the history is loaded again when *Sunshine*
  changes, at most every 20 s, and every 5 minutes; without a *Sunshine*
  the clear-sky sun counts as shone). An awning whose `extension_sensor`
  is a sun_exposure awning's (else, for an awning with another shade
  action, the sun_exposure awning whose *Clear-sky extension* has the
  attribute `cover` equal to the awning's cover or its paced cover's
  `original`): sun_exposure's `awningEntities` gives its
  targets' *Clear-sky sun* sensors; no view, and the sun line and the bar
  take their `periods_today` (and `periods_tomorrow` for *Next sun*)
  merged, sun on any target, with the awning's own sun sensor as the
  sunshine; a
  drawing of the position
  (tap: the cover's dialog) with open, stop, close (an awning reaches
  out from the wall: retract, stop, extend; with a `valance_cover` in
  the awning sensor's `inputs`, a row for it below: the valance hanging
  down by its position (0 % up), tap: its dialog, with up
  (`close_cover`), stop and down (`open_cover`), sent straight to the
  valance cover, not through the send queue); the slats where the cover
  tilts (open, close, and a slider with *set tilt position*; a hint while
  `tilt_target` is set); the mode's options as buttons (an awning's
  `manual`, `closed`, `shade`, `auto`, `open` shown as `closed`); while
  the override is on, who moved it, from where to where (its `move`) and
  until when (a time, or until the target changes) with *End* (*End
  override*); each of `errors` as an alert. Commands go to the paced cover.
- `shade-control-groups-card.js`: the groups card
  (`custom:shade-control-groups-card`; `title`, `groups`: group covers by
  entity ID, or `{name, covers}` with paced covers, or `{name, cover}`;
  editor: title and group covers). Without `groups`, every group cover:
  `all_blinds`, the floors (by level) or areas, the facades (N, E, S, W),
  `all_awnings`, named from the floor and area registries and the texts.
  Per row: the name (tap: the group cover's dialog; without a cover not
  tappable), "n blinds · 2 open, 1 closed" (open: 100 % or no position;
  partly open, closed, moving, unavailable; for awnings out, partly out,
  in), and `cover.open_cover`, `stop_cover`, `close_cover` on the group
  cover or the paced covers (no confirmation); awnings (device class
  `awning`) get retract, stop, extend as text buttons. As many groups
  side by side as fit (at least 300 px each).
- `shade-control-status-card.js`: the status card
  (`custom:shade-control-status-card`; `awnings: true` adds "the awnings
  are retracted" to the protection banner). Finds the controller's
  entities. The master switch as a switch (`switch.toggle`), chips for
  wind and rain protection, shading and hot season (coloured while on;
  tap: their dialog), the season select (a hand while not `auto`; tap:
  its dialog), *Re-send all*; while the master switch is off, the
  simulation banner with a button (`switch.turn_on`); while wind or rain
  protection is on, a banner with its `until`.
- `shade-control-why-card.js`: the why card
  (`custom:shade-control-why-card`; `blind`, `name`; the blind card's
  editor). "Name: why <target>?" (the target as a chip) with *Re-send*
  and, for admins, *Controller rules* and *Blind's rules* (see *Edit
  rules* above); the `trace` as a table: each row's number, name
  (translated) and state (active green, inactive grey), and from `rows`
  its *When* (blind conditions, modes and HA conditions in words,
  `and`/`or`/`not` nested; "always" for none) with the timing below it
  (wait, keep, "only while", keep until raised, the blind's delays) and
  its *Target* (with the shade action: lift, tilt, open limit, block the
  sun, the awnings'). The words come from the integration's selector
  translations (`loadBackendTranslation`). Below 440 px card width
  (container query) *When* and *Target* move under the name. The row named
  by `rule` bold with "➜" and "(simulated)" while `simulation` is set, the
  rows below it grey, "not checked". Then `reason` (translated),
  `pending_until`, `last_command` (first word translated) with
  `last_command_at`, the slats (`profile_angle` → `tilt_target`), each of
  `inputs` with its name and state, `errors` as alerts. Renders again when
  the target or an input changes.
- `shade-control-timeline-card.js`: the timeline card
  (`custom:shade-control-timeline-card`; `blind`, `start` and `end`: the
  hours shown, default 0 and 24). Today (midnight in the time zone of
  the user's profile) as lanes: Target (`history/history_during_period`
  of the target sensor, coloured as the blind card's chip, labelled with
  the translated state), Sunshine (the sun sensor on), Clear-sky sun
  (the window's clear-sky sensor on, then ahead of now today's periods,
  lighter and striped: the forecast; from the sensor's `periods_today`,
  else the events of the window's clear-sky calendar (translation key
  `clear_sky_sun`; sun_exposure leaves it disabled); without the sensor
  the calendar for the whole day; for an awning with sun_exposure
  targets, their sensors' histories and `periods_today` merged, no
  calendar), Position (the cover's
  `current_position`, else open 100 and closed 0, as a step line; a mark
  at the start of each hand move from the override sensor's `last_move`,
  its text as the title; a click on a mark shows it below the lanes, as
  the log card's line, a second click hides it; else a hint while there
  are marks); a line at now, the times below (as many as fit). The cover
  and the override sensor are loaded with attributes, the others
  without. Loads again when one of its entities changes (at most every
  20 s) and every 5 minutes. ‹ day › in the head (`dayNav`): an
  earlier day, the whole day from the history (no forecast note, no now
  line), and no reloads on changes.
- `shade-control-inputs-card.js`: the inputs card
  (`custom:shade-control-inputs-card`; `title` (`false`: none), `rows`
  (default true), `hide_sun_sensors`, `add`, `hide`). The master switch's
  `rule_inputs` (and `add`), without `hide`, the blinds' sun sensors if
  asked and entities without a state, as tiles: full name (friendly name,
  as "Kitchen Sunshine", not "Sunshine") and state, below
  the rows using it (translated); a tile is marked while one of its rows
  is active (not `inactive`) in some blind's `trace`, and that row is
  bold. The blinds' (and awnings') sun sensors come last, under a
  heading of their own if there are others. A tap (or Enter) opens the
  entity's dialog, where a helper can be switched.
- `shade-control-sensors-card.js`: the sensors card
  (`custom:shade-control-sensors-card`; `title`). A tile each for the
  shading season, the hot season, wind and rain protection (those the
  controller has): its state, marked in the status card's colour while
  on; each sensor behind it (`sensors`, else `sensor`) with its state,
  a tap opening its dialog; a season's `threshold` as "on from …, off
  below …" (threshold minus `hysteresis`, with the sensor's unit); for an
  `overridden` season, that it's set by hand and its `automatic` state. A tap
  elsewhere on the tile opens the controller's entity.
- `shade-control-log-card.js`: the log card
  (`custom:shade-control-log-card`; `blind`, `hours` (default 24, at
  most a week), `title` (`false`: none); the blind card's editor). One
  line per event, newest first, from `history/history_during_period`
  with attributes of the target sensor, the override, the mode and the
  cover: a target change ("Target Shade (7. Heat: close fully)", the
  translated `reason` below; a state without `rule`, as while Home
  Assistant starts, is left out and a change counts against the last
  target shown, so a restart leaves no line), a command (a new
  `last_command_at`; on the line of the last target change up to a
  minute before it, else a line of its own), a hand move (each
  `last_move` once, at its `start`: who, from where to where (position,
  slats; the states for a cover without either; `describeMove` in the
  shared part) and, below, what it led to; an override that came on
  within 3 s of the move and that it started is on its line, with
  `until`), an override on without such a move (as before this
  attribute: `cause` and `until`, or "the next target change"), the
  override's end, a mode change, the cover where it stopped (not opening
  or closing, with the position between 0 and 100; not where a hand move
  stopped). A click (or Enter) opens the entity's
  dialog (`hass-more-info`). Loads again 3 s after one of the entities
  changed; at most 60 lines, in a box about 10 lines high that scrolls.
  ‹ day › next to the title: an earlier day shows that whole day (its
  lines without the day before the time), and doesn't reload on changes.
- The day shown (`dayShown`, `showDay`, `onDayChange`, `dayNav`,
  `handleDayNav` in the shared part): per blind (its cover, the cards'
  `blind`), shared by its timeline and log cards, so both switch
  together; kept until the page is loaded again; today when none or not
  in the past. ‹ the day before, › the day after (not past today), the
  day's name (Today, Yesterday, else weekday and date) opens the
  browser's date picker (`showPicker` of a hidden `input type=date`,
  `max` today). Days are midnights in the time zone of the user's
  profile (`startOfDay`; the next one 36 h later, so 23 and 25 hour days
  work).
- `escape`, `fire`, the texts, the target colours, the translation of
  reasons and commands, the trace's lines, times and today's midnight are
  in the shared part. A blind's window also gives its clear-sky calendar
  (the sun_exposure calendar entity of the same config entry).
## The strategy and its pages

- `shade-control-strategy.js`: the pages. Options: `columns` (default 3),
  `group_by` (`floor`, `area`, `none`; default floor if any blind's area
  has one, else area if any has one), `sun` (sun_exposure's options for
  its pages), `facades` (`north`, `east`, `south`, `west` → a label ID or
  a list of them), `inputs` (`hide`, `add`: lists of entity IDs).

- Blinds and their entities are found by device (model `Blind`,
  `Awning`, `Controller`) and by domain and translation key, so renamed
  entity IDs don't matter. Awnings (model `Awning` or a paced cover with
  device class `awning`) have their own page, not the Blinds page.
- Pages have no icons, so the tabs show their names.
- A blind's sun sensor comes from the target sensor's `inputs`. If
  sun_exposure is loaded, its strategy's `windowEntities` gives the window
  (from the sun sensor, else from the profile angle or the open limit
  input, so a blind with a sun sensor of its own still has its window):
  its clear-sky sensors and its orientation (waiting up to 3 s for its
  file): blinds are ordered the way the sun goes round (a window placed on
  a facade by the facade's orientation, `facing`; facing the same way,
  placed ones first, by `along`, reversed in the southern hemisphere, then
  by name, as in sun_exposure's `windows()`; an awning with a
  sun_exposure awning by the awning's own `facing` and `along` from
  `awningEntities`), and grouped into
  facades (within 45° of north, east, south, west; only facades with
  blinds). A blind without an orientation gets its facade from `facades`:
  a label on its paced cover or its device.
- The house: the status card, full width, on every page.
- Several blinds at once: the groups card, full width, with all blinds, each floor
  (or area) and each facade; a group's row uses shade_control's group
  cover if it has exactly these blinds, else the blinds' paced covers by
  entity ID (not by area, which would reach hidden originals too, past
  the queue).
- Per blind: the blind card, its name leading to the blind's own
  Decisions subview. Floors (or areas) have a large markdown title
  (`## …`, text only, full width) above their blinds, so they stand out
  from the blinds' names.
- Awnings page (only with awnings): the status card (`awnings: true`),
  the groups card with all awnings, and per awning a section with the
  blind card and, if it has a sun_exposure awning (its target sensor's
  input `extension_sensor` is a sun_exposure awning's entity, unique ID
  `awning_…`, else the awning whose *Clear-sky extension* names its
  cover) and sun_exposure's `sun-exposure-awning-card` is defined, that
  card below it (`awning:` the extension sensor).
- Decisions page: the status card; the sensors card and the inputs card
  (all inputs, with their rows; the dashboard's `inputs.add` and
  `inputs.hide`), each across all columns; then per blind
  (blinds first, then awnings) the why card, the timeline card and the
  log card (Home Assistant's logbook of cover, override and mode for one
  without a target sensor), each card across the whole
  width (the section spans all columns; the why table needs the room).
  Each blind's section also is a
  subview of its own, `decisions-<paced cover object ID without
  _wrapper>`, which its name on the other pages leads to (a dashboard
  can't scroll to a section).
- Sun pages: if sun_exposure's strategy is there (the same wait as for
  `windowEntities`), its `generate` with the option `sun` (its `columns`,
  `group_by`, `order`) and `awnings: false` (its Awnings page left out:
  ours has its awning cards), its pages appended unchanged but without icons,
  so all tabs show names. If it throws, the dashboard has no sun pages
  instead of failing.
- Labels in English and German (by the user's language); entity states
  are translated by Home Assistant (`formatEntityState`). The cards
  translate shade_control's fixed English texts themselves (the default
  list's row names, which are stored in English, recipe names added in
  English, rule states, reasons and the first word of `last_command`),
  longest text first. Entity names come from Home Assistant's system language.
