# Shade Control: notes for AI assistants

The docs are the spec: the user docs (README, `docs/*.md`) say what a
normal Home Assistant user needs, short; `docs/internals.md` has every
detail beyond that. Keep details out of the user docs and put them in
internals. Where docs and code disagree, ask which one is meant.

| Docs | Code |
|---|---|
| `README.md`: pitch, entities, module boundaries, install, getting started | everything; keep it short |
| `docs/rules.md`: rule model, default list, timing, recipes, YAML, per-blind differences | `engine.py`, `rules.py`, `blind.py`, `config_flow.py` |
| `docs/shade-actions.md`: actions, commands, pacing, block the sun, open limit | `blind.py`, `controller.py`, `shading.py`, `schema.py` |
| `docs/modes.md` | `select.py`, `blind.py` (`set_mode`), `services.yaml` |
| `docs/manual-override.md` | `override.py`, `blind.py` |
| `docs/paced-covers.md` | `cover.py`, `wrapper.py`, `groups.py`, `blind.py` (`manual_command`) |
| `docs/covers.md`: which covers work, what each feature gives | `blind.py` (`_command_for`, `_position`), `config_flow.py` (feature checks), `override.py` |
| `docs/testing.md` | `testing.py`, `blind.py`, `config_flow.py` |
| `docs/troubleshooting.md`: symptoms and where to look | everything it points to; check it when a default or a behaviour it names changes |
| `docs/wind-and-season.md` | `engine.py`, `controller.py`, `binary_sensor.py` |
| `docs/sun-exposure.md`, `docs/migrating.md` | `config_flow.py` (suggestions) |
| `docs/awnings.md` (optional add-on): follow the extension, limits, valance, the awning's modes, blinds behind an awning | `blind.py`, `shading.py`, `controller.py`, `select.py`, `rules.py`, `config_flow.py` |
| `docs/example-set-and-forget.md`, `docs/example-on-a-schedule.md`, `docs/example-good-night.md`: whole configurations and their reasons | `rules.py` (recipes), the default list |
| `docs/dashboard.md`: pages, strategy options, card YAML; `README.md` (Dashboard) the short version; `docs/internals-dashboard.md` | `dashboard.py`, `frontend/` (strategy, cards, shared part) |
| `docs/glossary.md`: every term, a few words each, with a link | the translations (UI names); check it when a term, name or default changes |
| `docs/internals.md`: the details behind all of the above | everything |

## Keep in sync

- A user-visible change updates the docs, both `translations/en.json`
  and `translations/de.json`, and `docs/changelog.md` (under the day,
  newest first, as a user would notice it) in the same commit.
- The dashboard and its cards link to `README.md#dashboard` (`documentationURL`): keep that heading. It
  calls sun_exposure's `windowEntities` and `generate` (an interface
  between the repos).
- The default rule list must keep reproducing the reference behaviour in
  `tests/test_reference.py`.

## Design decisions (from the plan, settled with the user)

- One job: modes, sensors and conditions → reliable cover commands. No code
  import from sun_exposure; every input is any entity or an HA condition.
- Selecting a mode always re-sends, even the same one. Scenes can't force a
  re-send (HA skips unchanged selects).
- Sun sensor unknown → hold. Window unknown (no sensor on, one unknown) →
  hold, both forms. Occupancy unknown → occupied (the cautious side, never
  hold). Season, hot season, wind or rain sensor unknown → keep the last
  state. Delay enables unknown → on.
- No window sensors: closed. No occupancy sensors: occupied. Rows behave
  as without these inputs.
- Occupancy sensors: set on the controller (presence at home), a blind's
  own (its room's) replace them. Home and room presence are one fact; the
  presence recipes use `occupied` / `not_occupied`, not an entity.
- Every rule row is an ordinary row: the default rows (wind protection
  included) can be changed in every field, moved and deleted, on the
  controller and per blind. No row is re-added, no field restored; an empty
  list stays empty (only a never-edited list is the default list). Row
  options instead of special rows: `blind_delays`, target `mode`. Don't add
  restrictions "for the user's own good".
- With the default list, wind protection acts in every mode and with the
  master switch off (it is above the master row); when it
  clears, `manual` blinds stay, all others are re-sent. Rain protection
  works the same way (row 2), but only for blinds with *Protect from rain*
  (default: awnings only); for the others *Rain protection on* is false.
- Awnings: `open` and `closed` both retract; only `shade` extends. Their
  mode and target are labelled In / In (open) / Out (translation keys
  `awning_mode`, `awning_target`); the states stay the same.
- Position limits (blinds only): hard limits applied after the rules, in
  the command itself. Lowest: never `close_cover` (closed, Close and a
  favourite become the limit). Highest: never `open_cover`; protection
  ignores it unless *also during protection* is on (a limit that protects
  the blind). Moves outside them by anyone else are sent back at once, in
  every mode. "Only while" entities unknown → on. They cross: lowest wins.
- Modes set by hand rank above time, presence and calendar rows.
- Awnings are an optional add-on: a blind without awning settings takes
  the code path it took before; the forms show awning fields only for
  awnings, or for blinds sun_exposure places under one. An awning has
  the usual modes (manual labelled *By hand*); on Auto the rule list
  decides, with default rows *Dry after rain* (7) and *Nobody home:
  awnings in* (9, below heat) for awnings only. Whether a blind counts
  its awning's shade is the blind's: by default it does, wherever the
  awning is (also moved by hand); its switch *Ignore the awning* or a
  row's own shade action (*Ignore the awning*) make it shade as if there
  were no awning. An awning going in is never counted.
- The master switch is a row, not a gate in the code: the default row 3
  has the target `simulation`, the only target that doesn't win. The rows
  below decide and are shown (`closed_simulation`), nothing is sent; rows
  above act. Hand moves count during a simulation; when it ends (or the
  switch is turned on) every override ends and every target is sent.
- A new installation starts with the master switch off (nothing in the
  controller's store yet); an existing one keeps its stored state, a
  store without it counts as on. Tests set up an existing installation
  unless `setup(..., new_installation=True)`.
- The shade action's default is *Close* (works on every cover). Config
  entries before 1.2 that never chose one get *Favourite position*
  stored by the migration, so existing installations don't change.
- *Keep until raised by hand* (`keep_until_raised`) is a row option, a
  keep with no end time: only a counted hand move **up** ends it (not
  down, not the slats, not moves while the condition holds), and that move
  starts no override: the rules decide at once and the target is sent even
  if unchanged. Also ended by the keep time (latest end), *keep only
  while*, `set_mode` and a fully open cover (no latch starts then either).
  It survives restarts, re-sends and the master switch.
- A hand move is every manual change until 5 s without one while the
  cover stands still (a wheel's correction is part of it), judged once at
  its end from where it began to where it stopped. Slats count only if
  the position moved less than 3 % in it (they turn fully with a lift).
  Sending back within the position limits stays immediate.
- A hand move while the target is `hold` starts no override when the
  override ends at a target change (it would change nothing); with an
  end after minutes or at a time it does. "Pause" isn't used for the
  override in any text: it is the *manual override* (*Manuelle
  Übersteuerung*); the queue has a *gap between commands* (*Abstand
  zwischen Befehlen*).
- One send queue for the controller with a gap between any two commands
  (some blind controllers lose commands that come too quickly).
- A blind stores only the overridable settings set for it (choice ≠
  Controller default, field not empty), even if equal to the controller's;
  the rest follows the controller, also later changes. Never store
  "differences from the controller": they freeze when the controller changes.
- Decisions start only once HA has started (inputs may not exist before).
- Entity ids are set explicitly from the cover's object id (avoids the
  2026.11 area prefix).
- A user's or another automation's context is never "our own" change; only
  context-less changes are judged by the travel window.
- Paced covers: one per blind, commands through the send queue, stop past
  it. The moves its commands cause are manual moves (override where one would),
  never changes the mode. *Hide the original cover* is optional per blind
  and off by default, also in bulk add (HACS review: renaming another
  integration's entity must be an explicit choice); stored settings stay:
  hidden, the original becomes `…_raw` and the paced cover takes its ID,
  aliases, labels, icon and voice exposure (moved back when shown); shown,
  the paced cover is `…_wrapper`. No label of our own on paced covers. A blind's cover
  setting holds the original's current ID and follows renames.

## Style

Plain words, short sentences, British spelling, as in sun_exposure.

Nothing specific to one installation: no product or controller names (say
"some blind controllers"), no entity ids or names from a real house. Example
entities are generic English (`input_boolean.nobody_home`,
`cover.living_room`); text a user sees, such as recipe names, comes from
the translations.
