# Development

Please don't open large pull requests. With AI, code is cheap; what counts
is the idea and the design. Instead, open an issue with your idea or wish
and let's talk about it. Once the design is settled, the implementation is
the easy part. Pull requests for small bug fixes are welcome.

```bash
uv venv && uv pip install -r requirements_dev.txt
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

How it behaves in detail: [internals](internals.md).

## Layout

| File | What |
|---|---|
| `engine.py` | Rule state machine (first active row sets the target), shading and hot season, wind and rain protection (pure) |
| `rules.py` | The default list, recipes, merging the controller's list with a blind's differences (pure) |
| `shading.py` | Cut-off tilt, calibration, open-limit conversion, lift follower (pure) |
| `override.py` | Own-command log, override end conditions (pure) |
| `const.py` | Constants: settings keys, targets, modes, blind conditions |
| `schema.py` | Defaults, the rule schema, settings merging |
| `blind.py` | One blind at runtime: evaluates rows, picks the target, builds commands |
| `controller.py` | The controller: inputs, master switch, store; the send queue (pacing, tilt sequences) |
| `testing.py` | Test mode: a blind's inputs set by hand, simulated or executed |
| `config_flow.py` | Config flow (bulk add), options menu (rule editor, recipes, YAML), blind subentry flow, registry suggestions |
| `wrapper.py` | Paced covers: their IDs, hiding and showing the original, following renames |
| `groups.py` | Group covers: all blinds, all awnings, floors (or areas), facades |
| `dashboard.py` | Serves the `frontend` folder and loads the strategy in the frontend |
| `frontend/` | The dashboard strategy, its cards and their shared part (JavaScript, runs in the browser) |
| `__init__.py`, `services.yaml` | Setup, the actions `set_mode` and `resend` |
| `entity.py`, `select.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, `button.py`, `cover.py` | Entities (`cover.py`: the paced cover) |

## Tests

- `test_engine.py`, `test_rules.py`, `test_shading.py`, `test_override.py`:
  the pure parts.
- `test_reference.py`: the default list reproduces the fixed engine (every
  mode × shade × season × wind × kind, and every delay with its enable sensor).
- `test_commands.py`: queue, pacing, tilt sequence, block the sun,
  follow the open limit, master switch, forced re-sends.
- `test_paced_covers.py`: paced covers (pacing, stop, override, limits,
  hiding and showing the original, renames, form checks).
- `test_manual_override.py`, `test_hand_moves.py`: overrides, and the
  last move by hand (from where to where, by whom, what it led to).
- `test_latch.py`: keep until raised by hand.
- `test_simulation.py`: the target `simulation` and the master switch.
- `test_heat.py`, `test_room_inputs.py`: the hot season, window,
  occupancy and rain protection.
- `test_season_select.py`: the seasons set by hand.
- `test_position_limits.py`, `test_tilt_steps.py`: position limits, and
  slats that turn in motor steps.
- `test_groups.py`, `test_dashboard.py`: group covers, serving the
  dashboard.
- `test_testing.py`: test mode.
- `test_translations.py`: the translations are complete and the same in
  every language.
- `test_recipes.py`, `test_setup.py`, `test_config_flow.py`.

`tests/conftest.py` has covers that record their calls, and `wait_idle()`,
which waits for the send queue (it's a background task, not covered by
`async_block_till_done`). The recorded covers are plain states; calls to
real cover entities (the paced covers) are passed on to them, and area,
floor and label targets are resolved as Home Assistant does.

## Icon

`docs/brand/icon.svg` and `dark_icon.svg` are the sources of the brand
icons in `custom_components/shade_control/brand/`: render each at 256 px
(`icon.png`) and 512 px (`icon@2x.png`). Same style and colours as
sun_exposure's icon: its window, with a blind half down and a control badge.
