# Internals

How shade_control behaves in detail, for development. The user docs say
what a user needs; this page has the rest. Both together are the spec.

## Rule engine (`engine.py`, `blind.py`)

### State machine

One machine per row; the target is the highest row that is Active or
Leaving.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Inactive
    Inactive --> Entering: condition true
    Entering --> Inactive: condition false
    Entering --> Active: wait elapsed, or no wait
    Active --> Leaving: condition false
    Leaving --> Active: condition true again
    Leaving --> Inactive: keep elapsed, or no keep
```

- A row's condition is its blind conditions, its modes and its HA
  conditions, ANDed. A row with both forms of a fact never applies.
- A row with a wait or keep counts from when its wait ends until its keep
  ends.
- *Wait only while*: when it stops holding during the wait, the row
  applies at once. *Keep only while*: when it stops holding, the row ends
  at once.
- A pending wait or keep is cancelled when the condition flips back.
- **Immediate evaluation** (setting a mode, a re-send, a restart): no waits
  and no keeps; a row whose condition holds is Active, any other Inactive.
  A latch (below) is the exception: it stays.
- Rows are evaluated again when an entity they use changes, once a minute
  (time, sun and template conditions), and, for rows with the cover
  conditions, on every cover change.
- Decisions start only once Home Assistant has started.

### Unknown inputs

| Input | Unknown counts as |
|---|---|
| Sun sensor | hold |
| The cover (*Cover fully open / not fully open*) | hold |
| Window sensors (none on, one unknown) | hold |
| Occupancy sensors | occupied |
| Shading season, hot season, wind, rain | the last known value |
| *Only while …* sensors (delays, position limits) | on |
| Entities in Home Assistant conditions | false |

Hold: as *the last known value*. But if a row was false only because of
that sensor, the rules stop at this row until the sensor is known again or
another part of the row's condition becomes false. An unknown condition
freezes a row: its state stays and its timer stops.

### Blind conditions

| Fact | YAML |
|---|---|
| The blind's sun sensor | `sun`, `not_sun` |
| Shading season (*Ignore shading season* makes `season` true; `not_season` stays the real season) | `season`, `not_season` |
| Hot season | `hot`, `not_hot` |
| Wind protection (the controller's and the blind's own sensors) | `wind`, `not_wind` |
| Rain protection; true only for blinds with *Protect from rain* | `rain`, `not_rain` |
| Window sensors: any on = open; none = closed | `window_open`, `window_closed` |
| Occupancy: the blind's own sensors, else the controller's; any on = occupied; none = occupied | `occupied`, `not_occupied` |
| The master switch | `master_on`, `master_off` |
| The cover: fully open = position 100 %, or the state `open` without a position; `opening` and `closing` aren't | `cover_open`, `cover_not_open` |
| The manual override (only one form) | `override` |

Older stored rows with the blind conditions `mode_manual` and `mode_set`
are converted to modes when read.

### The blind's delays

`blind_delays: true` (on in the heat and sun rows): the row's wait is the
blind's shade delay, only while its *Shade delay only while …* sensor is
on; its keep is the open delay, only while its *Open delay only while …*
sensor is on. Unknown counts as on; no sensor: always. The row's own wait
and keep aren't used.

### Keep until raised by hand (the latch)

- After the condition ends, the row is Leaving with no end time, or with
  its keep time as the latest end.
- A counted hand move **up** (the position rises by at least the minimum
  position change from where the blind was last left; without a position:
  open after closed) releases every latched Leaving row. Moves down, the
  slats alone and moves while a row is still Active don't count.
- The releasing move starts no override and ends one that was running. The
  last command is forgotten, so the next target is sent even if it equals
  it, and it's sent at once. A paced-cover command that releases a latch
  isn't dropped from the queue.
- No latch starts while the cover is fully open, and a latch ends when the
  cover becomes fully open: there is nothing left to raise. A hand move
  is judged only 5 s after the cover stops, so a raise to fully open finds
  the latch already gone: a move that began while a latch held and finds
  none left when it's judged still counts as the releasing move (no
  override; the rules already decided when the cover became fully open).
- Also ended by the keep time, *keep only while*, and `set_mode`.
- Survives immediate evaluation (restart, re-send), the master switch and
  protection. Latched rows are stored with the blind by rule id and
  restored; a row that no longer exists is dropped.
- Hand moves count as for the override: not during a test, with *Manual
  moves: Ignore them*, in mode `manual` or while protected; during a
  simulation they do. With manual moves ignored, a warning is logged when
  the blind loads.
- Trace: `leaving until raised by hand (at the latest …)`.

## Rule list and per-blind differences (`rules.py`, `config_flow.py`)

- The list is stored as written. Rows without an id get one.
- A never-edited list is the default list; an empty list stays empty.
- The forms' preview uses the unsaved list and differences, without waits.
- A blind stores only its differences, by row **id** (`wind`, `sun`,
  `default`, … for the default rows, a random id for added ones):
  - *Rows to leave out*.
  - *Extra rows*: `after: <rule id>` sets where each goes (`after: ""` =
    at the top); without it, just above the heat row.
  - *Changed rows*: `<rule id>: {fields}`. Only the fields given are the
    blind's own. An own version from the dialog has every field.

| On the controller | The blind's differences |
|---|---|
| Rows moved | Stay with their rows. |
| A field of a row changed | The blind gets the new value, unless it has its own value for that field. |
| A row deleted | Leaving it out and changes to it no longer apply. |
| The row an extra row goes after deleted | The extra row goes to the default place (above the heat row, else the sun row, else *Otherwise open*, else at the end). |
| A row deleted and added again | A new row with a new id: the old differences don't apply. In YAML, keep the old `id` and they do. |

*Rules of this blind* lists differences that refer to rows the
controller's list no longer has; saving the blind removes them.

Recipes: rows copied into the list with a fresh id, in the user's
language. A recipe's `after` anchors are default-row ids; the first one
present in the list is used.

## Commands (`blind.py`, `controller.py`)

- A command is sent when the target changes. The comparison is with the
  last command sent, including the whole shade action (a changed tilt %
  counts as new) and any position limit.
- **Always re-sent**: selecting a mode (even the same one), `set_mode`,
  `resend`, the re-send buttons, the master switch turned on, wind or rain
  protection clearing (blinds in `manual` stay).
- `set_mode` with `send: false`: sets the mode, ends an override, drops a
  command still waiting for the blind and sends nothing; the new target
  counts as sent (`last_command`), so only a later change is sent.
  Moves that follow the sun carry on as usual.
- **Moved during a hold**: a hand move (any cause, also one below the
  minimum, not during a test) that ends while the target without the
  override is `hold` sets `moved_in_hold`. Until the next command goes
  out, the comparison treats the last command as unknown, so the next
  target is sent even if it equals it. Cleared by a command sent and by
  `set_mode` with `send: false`; stored, so it survives a restart. A hold
  nobody moved the blind in ends without a command when the target is
  the last one sent.
- After a restart, a command is sent only if the target differs from the
  last command before it (or the blind was moved during a hold).
- Scenes can't force a re-send: HA skips a select that already has the
  value.
- Saving the controller's settings reloads the blinds; a blind in `shade`
  whose shade action changed gets the new command.

### Shade actions as services

| Shade action | Services |
|---|---|
| Favourite position | `stop_cover` (many one-way radio motors go to their stored position on stop while still; doesn't drift) |
| Close | `close_cover` |
| Position | `set_cover_position` |
| Lift and tilt | `close_cover` for 0 %, `open_cover` for 100 % (no tilt then), else `set_cover_position`; then, once the cover has stopped moving, `set_cover_tilt_position` |
| Awning fully out | `open_cover` |

`open`, `closed` and `protected` retract an awning (`close_cover`).
An awning's mode select and target sensor have the translation keys
`awning_mode` and `awning_target` (labels In, In (open), Out; own icons);
entity IDs, unique IDs and states are a blind's.

### Pacing

One queue per controller, one command after another, with a gap
between any two (default 2 s, 0–10 s). A new command for a blind replaces
one still waiting for it. A cover that is unavailable: its command is
skipped and logged, and the target is sent when it's back.

### Controller defaults

The shade action, positions, the settings of block the sun and the open
limit (not their sensors), the shade and open delays and the manual
override settings are set on the controller and can be set per blind.
Only the blind's own values are stored, also one that equals the
controller's; everything else follows the controller, also later changes.
Never store "differences from the controller": they freeze when it
changes.

## Tilt that blocks the sun (`shading.py`)

For horizontal slats of width **w** and spacing **s** (vertical distance
between two slats), direct sun at profile angle **ε′** is just blocked at
the cut-off angle

**β = arcsin((s / w) · cos ε′) − ε′** (degrees from horizontal).

- High sun gives β ≤ 0: horizontal slats suffice, and slats that open
  beyond horizontal open further, as far as the calibration goes.
- If (s/w) · cos ε′ > 1, even closed slats can't block it: the slats close
  fully.
- The formula assumes flat slats; the safety margin covers curved ones.
  The profile angle is defined in
  [sun_exposure's math notes](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/math.md).
- Calibration: `angle:tilt` points, interpolated linearly. Slats that open
  beyond horizontal have a negative angle there. With many controllers the
  tilt % follows motor run time, not angle: add points where it doesn't
  change evenly. The default `-2:100, 15:75, 31:50, 54:25, 90:0` was
  measured on a common blind.
- Re-tilt: in steps of the minimum change (default 5 %), at most every
  re-tilt interval (default 10 min). Each re-tilt runs the motor, and a
  controller that estimates the tilt from run time drifts a little with
  each run. The tilt is rounded down (more closed) to a multiple of the
  step, so between steps the slats are a little more closed than needed.
  That matters when the sun sinks while the blind shades (west windows in
  the afternoon): a 5 % step near closed is about 7° with the default
  calibration, more than the margin. More closed goes from any change,
  more open only from a whole step. After a restart the first re-tilt
  starts from the cover's tilt as it is, not from nothing: the same
  tilt isn't sent again, and the interval doesn't start anew. Slats that
  turn in steps: see below.
- The lift goes down once (the tilt sequence); then only the tilt follows
  the sun. Profile angle unknown: keep the tilt.
- Target sensor attributes: `profile_angle`, `cutoff_angle`,
  `tilt_target`, and with tilt steps `tilt_steps_closed` and `tilt_steps`.

### Slats in steps (`shading.py`, `blind.py`)

Some blind controllers turn integrated slats by a number of motor steps in
one command and count the steps from open: the controller sends
`round(tilt × N / 100)` steps (its own tilt %, 0 = open). The per-blind
setting *Tilt steps* (N, 1–127; empty: continuous) makes shade_control
send only tilts that fall on a step:

- Only N + 1 tilts exist: `round(100 − 100 · k / N)` for k steps closed
  (in the cover's terms, 100 = open). The whole % is less than 1/100 of a
  step off for N up to 50, so the controller lands on exactly k. A
  controller that counts from the other end has the same grid.
- Block the sun: the next step on the safe side (more closed), `k =
  ceil(closed steps − N/200)`; the N/200 lets a tilt that is a step's whole
  % count as that step. Replaces the rounding to the minimum change.
- Fixed tilts (rules' *tilt* and the shade action's): the nearest step.
- Re-tilt: only when the step changes; the minimum change and the interval
  apply as before. Without this a change within one step sent a command
  the controller ignored, and the interval started anew.
- Re-homing: steps drift (quick changes back and forth most). The count
  of tilts sent since the slats were last at an end starts again with any
  lift command we send (the slats turn fully with a lift) and with tilt 0
  while the blind is fully down. When it has reached *Re-home after*
  (default 6, 0 = never) and the blind is fully down (`current_position`
  0), a re-tilt first sends tilt 0: at the lower end the controller runs
  the motor until it stops by itself, which ends any drift. The re-tilt
  follows once the cover reports tilt 0 and 2 s more (the controller takes
  a step command only from a motor at rest). Not when the re-tilt is to
  0 or the slats are already at 0. A blind shading part-way down can't be
  re-homed without moving it: there only lift moves reset the count.

## Lift that follows the open limit (`shading.py`, `blind.py`)

- The sensor is "how much of the glass, from the bottom, may stay
  uncovered" in % (100 = nothing to cover). shade_control does no window
  geometry.
- Cover position = open limit if the blind's travel matches the glass
  (default: 100 % at the top of the glass, 0 % at the bottom); otherwise
  interpolated between the positions where the bottom edge is at the top
  and at the bottom of the glass. 100 % always opens fully (and sends no
  tilt).
- Only while the blind is in `shade`. It follows up and down in steps of
  the minimum change (default 5 %), at most every interval (default
  10 min); a change that comes sooner is made once the interval has
  passed. Rounded down to a multiple of the step: down goes from any
  change, up only from a whole step (or to fully open).
- Sensor unknown: keep the position.
- With *Lift and tilt*, every lift move is followed by the tilt again.
  Combines with block the sun.

## Position limits (`blind.py`)

- Cover positions (0 = closed, 100 = open), not shares of the glass. If
  both are set, the lowest must be below the highest.
- Only for blinds whose cover supports `set_cover_position`; the form
  refuses others. If the cover changes later, a blind with a lowest
  position opens instead of closing; one with only a highest position
  closes.
- **Lowest:** `closed` and the shade actions *Close* and *Favourite
  position* send the lowest position instead (the favourite position can't
  be checked). A lift below it, fixed or following the open limit, is
  raised to it. Never `close_cover`.
- **Highest:** `open` sends the highest position instead. A lift above it
  is lowered to it (the open limit's 100 % becomes the highest position);
  with *Lift and tilt* the tilt is then sent too. Never `open_cover`.
- They cross: the lowest wins.
- Wind and rain protection ignore the lowest position. The highest applies
  during protection only with *also during wind and rain protection*.
- Moves outside the limits by anyone else are sent back at once, in every
  mode, with the master switch off, during an override and during a test
  (while protected, the highest position counts only if it applies then).
  It needs the cover to report the move. The move still starts an override.
- *Only while …*: unknown counts as on; empty: always. When it changes, a
  blind whose command the limit affects gets its command again, and one
  outside the limit when it turns on is sent back.
- Trace: *not below the lowest position* / *not above the highest
  position* when a limit changed a command.

## Manual override (`override.py`, `blind.py`)

- shade_control records each command it sends: context, time, action and
  expected end state. A change in one of its contexts is its own. A change
  in a user's or another automation's context is never its own.
- Changes without a context within the **travel time** (default 120 s)
  after its last command, heading toward that command's end state, are
  its own too (some controllers update state and position on their own
  timer while a blind moves). A position or tilt going the other way
  never is (slats closing after an open stay `open` at the same position).
  After a favourite-position command (no known end state), every
  context-less change within the travel time counts as its own.
- The travel time ends early once the cover has moved for the command
  and then stopped at its end (open/closed: position and tilt too, as some
  covers report the end position before the slats have turned). A cover
  that was already there keeps the whole travel time.
- A hand move that began after the command keeps its context-less
  changes to the end, even one that looks like the command's: a remote
  press can report its final position while still `closing`, then `open`.
- Changes while the cover is unavailable and the first state after it
  comes back don't count; nor do changes while protected or in mode
  `manual`. During a simulation (master switch off) they count.
- **One hand move, judged at its end:** manual changes belong to one
  move until none came for 5 s (`MOVE_QUIET`, fixed) while the cover
  stands still; a wheel's correction is part of it. Then it is judged
  once, from where it began to where the cover stopped: the minimum move,
  the slat rule, a raise that ends a keep-until-raised row. So an
  override starts (and a latch ends) 5 s after the cover stops, not while
  it moves. When a move begins, a command of ours still waiting in the
  queue is dropped (it would go out in the middle of it); after a move
  below the minimum the rules decide again and send it. Sending back
  within the position limits stays immediate; where our command stops
  the cover then is where the move ends. During a move our own changes
  don't move the anchor.
- **Minimum move:** measured from where the blind was last left (its own
  command, or the last counted move). Position and tilt have their own
  thresholds (default 15 % and 50 %); either is enough. Smaller nudges add
  up. A state change alone (`closing`) doesn't count; for a cover without
  position or tilt, ending up open after closed (or the other way round)
  does. 0: every change of that value counts. Remote presses and
  paced-cover commands are judged by how far the blind actually moves.
- **Slats turned by a lift:** a blind turns its slats fully before it
  lifts, and a remote press reports position and tilt together once it
  stops. So the tilt counts only at rest (not while `opening`/`closing`),
  and only if the position moved less than 3 % in that hand move (turning
  the slats can shift the reported position by a percent or two). A hand
  move with a bigger position change counts by its position alone; if
  that's below the minimum, the slats are measured from where it left
  them, so the next small change doesn't count the lift's tilt. Fixed,
  not a setting. Position or tilt unknown: the tilt counts at rest.
- **During a hold:** with the end *when the target changes*, a counted
  move while the target without the override row is `hold` starts no
  override (it would hold the blind just the same and end with the
  hold); the trace keeps naming the holding row. With an end after N
  minutes or at a time of day it starts as usual.
- `binary_sensor.<blind>_override` has `since`, `until` (a time, or
  `target_change`) and `cause` (`user`, `automation` or `remote`); the
  values that aren't times are translated in the frontend. While on,
  `move`: the hand move that started it, once the cover stopped.
- **Hand moves** (`MoveRecorder`, `HandMove` in `override.py`): every
  change that isn't our own belongs to a move, from where the cover last
  stood still (not opening or closing) to where it stops for 5 s, so a
  remote press with many state updates, and a correction right after, is
  one move. Our own changes during it don't end it; unavailable drops it.
  A finished move that changed the state, position or tilt is the override
  sensor's `last_move` (also stored, so it survives a restart): `start`
  and `end` (ISO times), `cause`, `from` and `to` (`state`, `position`,
  `tilt`), `outcome` and `sent_back` (sent back within the position
  limits). The outcome is the strongest of its changes, in this order:
  `hold_ended` (raised: a keep-until-raised row ended),
  `override_started`, `during_hold`, `override_on` (already on),
  `mode_manual`, `protected`, `ignored` (manual moves set to be ignored),
  `test`, `below_minimum`. The recorder keeps every change of it, so the
  cards read the moves of a day from the sensor's history.
- **When the target changes:** shade_control keeps computing the target as
  if the override row weren't there; when it differs from the one at the
  time of the move, the override ends and the new target is sent.
- **After N minutes / at a time of day:** the target is then re-sent.
- `set_mode` (also with `send: false`, which doesn't move the blind),
  `resend`, the re-send buttons and `button.<blind>_override_reset` end it.
- An override survives a restart, with its end condition.
- In the settings, one choice says what manual moves do; the next step
  asks only for the minutes or the time, the minimum changes and the
  travel time.

## Paced covers (`cover.py`, `wrapper.py`)

- State: the original's state, position, tilt, features and device class;
  unavailable while the original is. The attribute `original` names the
  original cover.
- Open, close, position, tilt: queued; a new command replaces one still
  waiting for the blind. Stop is sent at once, past the queue, and drops
  anything still waiting for that blind.
- Position limits apply as for the rules' commands.
- The moves its commands cause are manual moves with the cause `user` or
  `automation`; they never change the mode. Where a manual move wouldn't
  start an override (mode `manual`, override off,
  protected, a move below the minimum), the command is still sent, and the
  rules' next target change moves the blind again.
- **Hide the original cover:** the original is renamed to `…_raw` and
  hidden; the paced cover takes its ID. Area and floor targets, labels and
  the area dashboard skip hidden entities. The original's history moves to
  `…_raw`. Needs a cover with a unique ID, and `…_raw` must be free. On
  for new blinds that can be hidden, off for blinds added before paced
  covers existed. Turning it off, removing the blind or the integration
  gives the original its ID back and shows it; an original hidden by the
  user stays hidden. No label on paced covers.
- The blind's other entities keep the name people know the cover by
  (`select.living_room_mode`, also while the original is `…_raw`).
- A blind follows renames of its original cover; the paced cover keeps its
  ID.

## Wind, rain and seasons (`engine.py`, `controller.py`, `binary_sensor.py`)

### Wind and rain protection

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Calm
    Calm --> Windy: any wind sensor on
    Windy --> Hold: all wind sensors off
    Hold --> Windy: any wind sensor on
    Hold --> Calm: hold time elapsed
    note right of Hold: protection stays on during Hold
```

- Unknown sensors keep their last state.
- A blind's own wind sensors are added to the controller's.
- A mode set during protection is stored and applies when it clears. When
  it clears, `manual` blinds stay where the wind put them; all others get
  their target re-sent.
- Rain works the same way (Calm, Rain, Hold), with its own sensors and
  hold time (default 30 min), and acts only on blinds with *Protect from
  rain* (default: awnings).
- The status binary sensors have no device class (a status, not an alarm,
  so they don't appear among security entities). Their `state` attribute
  is `calm`, `windy` / `raining` or `hold`, and `until` is the end of the
  hold time.

### Shading and hot season

```mermaid
stateDiagram-v2
    direction LR
    [*] --> InSeason: no reading yet
    InSeason --> OutOfSeason: T < threshold - hysteresis
    OutOfSeason --> InSeason: T >= threshold
```

- Shading season: numeric sensor with threshold (default 16 °C) and
  hysteresis (default 1 K), or a binary sensor as it is. No sensor: always
  shading season. Unknown keeps the last state.
- Hot season: its own sensor, or the shading season's if that's a
  temperature (with the hot threshold, default 20 °C). A binary shading
  season sensor says nothing about heat: then it's never hot season. It
  starts out of season until the first reading.
- The 20 °C default: measured over two summers in one house, the bedrooms
  passed 25 °C on most days from a 24 h mean outdoor temperature of
  19–20 °C, and on every day from 24 °C.
- The two seasons are separate facts. *Ignore shading season* doesn't
  affect the hot season.

### Master switch and simulation

Kept across restarts. A new installation (nothing stored for the
controller yet) starts with it off; a store without it (older versions)
counts as on. The switch itself sends nothing and blocks nothing:
off, the default row *Master switch off* (target `simulation`) applies.

- A `simulation` row never wins. The first one that applies, or whose
  condition is unknown (the cautious side), marks the decision as
  simulated; the rows below decide as usual. A second one below changes
  nothing. Rows above it win as usual and are sent.
- Simulated: nothing is sent. "Would be sent" follows the change-only
  rule with its own last command (not stored), so it shows only where a
  command would really go out. Position limits still send a blind back.
- Hand moves count as live: overrides start, latches end.
- A simulation lasts while a `simulation` row applies, whichever row
  wins: protection above it doesn't end it.
- When it ends (no `simulation` row applies any more), every override
  ends and the target is sent, also if unchanged. Turning the master
  switch on also ends every override and re-sends every target (skipping
  waits), like *Re-send all*.
- Target sensor: state `<target>_simulation`, attribute `simulation` (the
  row), the row's trace line ends in "(simulation)", `reason` ends in
  "(simulation: 3. Master switch off)".

## Test mode (`testing.py`)

- Starting an executed test re-sends the target; later changes send only
  what changed. The target sensor has a `test` attribute meanwhile.
- An executed test also ends when Home Assistant restarts or the
  integration reloads. The blind then re-sends its real target.
- During an executed test, hand moves don't start an override. Real wind
  and rain protection always count: a test can switch them on, not off. A
  simulation can switch them off.
- The seasons, protection and the master switch change only for the
  tested blind. Rain protection on counts only for a blind with *Protect
  from rain*. A blind with *Ignore shading season* still meets *In shading
  season* rows when the test sets the season off.
- Inputs: sun sensor and window (live, on, off, unknown); the others live,
  on, off; mode; profile angle and open limit as values.
- Forced rows: the trace marks them `(test: true)` / `(test: false)`.
- Waits and keeps go on from the rows' current states. In an executed
  test, a new profile angle or open limit is followed only after the
  re-tilt or lift interval; *Skip waits and keeps* skips those too. The
  step (minimum change) still applies.

## sun_exposure suggestions (`config_flow.py`)

The four sensors are found through the entity registry (unique ids
`sun_exposure_<window>_<entity>`), so renamed entity ids don't matter.
The window:

1. named like the cover;
2. else the one whose name is part of the cover's ("Dining room awning"
   finds "Dining room"; the longest wins, two of the same length match
   nothing);
3. else the only window in the cover's area.

Disabled entities aren't suggested. Window and occupancy sensors are
suggested by device class (`window`, `door`, `opening`; `occupancy`,
`presence`) in the cover's area or on its device; motion sensors aren't.

## Target sensor attributes (`sensor.py`)

- State: the target, or `<target>_simulation` during a simulation.
- `rule`: the row that set the target ("8. Sun").
- `simulation`: the `simulation` row that applies, if any.
- `trace`: every row's state ("active", "entering until 14:05", "leaving
  until 14:20", "leaving until raised by hand", "inactive", "(unknown:
  hold)").
- `reason`: what happened to the command ("sent", "re-sent", "unchanged",
  "hold (…): no command", "would be sent (simulation: …)", "cover
  unavailable: sent when it's back", "mode set without sending: blind
  taken as it is"), with any position limit.
- `inputs`: the blind's input entities by setting, only those set:
  `sun_sensor`, `shade_delay_enable`, `open_delay_enable`,
  `profile_sensor`, `open_limit_sensor`, `lowest_position_while`,
  `highest_position_while` (one entity each), `extra_wind_sensors`,
  `window_sensors`, `occupancy_sensors` (lists). The occupancy sensors are
  the house's when the blind has none of its own. Entities in rule
  conditions aren't included (they are in the master switch's
  `rule_inputs`). For dashboards: they find the blind's sun sensor and
  the rest here.
- `pending_until`, `last_command`, `last_command_at`.
- `errors`: conditions that aren't valid (such rows never match) and
  unknown blind conditions.
- `rows`: the blind's rule rows as stored (without `id`), in the order of
  `trace`: blind conditions, modes, conditions, target, timing and shade
  action. Not recorded (`_unrecorded_attributes`): it only changes with
  the configuration. For the why card.

## Dashboard (`dashboard.py`, `frontend/`)

A dashboard strategy, `custom:shade-control`, generated in the browser
from the registries and states, and the blind card. The integration
serves the `frontend` folder at `/shade_control/` and loads the strategy
with the frontend (`add_extra_js_url`), on every page, so the card works
on any dashboard without a resource. Its `?v=` is a hash of the folder's
`.js` files (the manifest's version doesn't change with an install from
a commit); the strategy loads the other files with the same `?v=`
(`import()` of `import.meta.url`'s query), so a browser never mixes old
and new files.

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
  slat slider is dragged). It shows: the name (tap: `navigation_path`,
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
  the clear-sky sun counts as shone); a
  drawing of the position
  (tap: the cover's dialog) with open, stop, close (an awning reaches
  out from the wall: retract, stop, extend); the slats where the cover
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
  `awning`) get retract, stop, extend as text buttons.
- `shade-control-status-card.js`: the status card
  (`custom:shade-control-status-card`; `awnings: true` adds "the awnings
  are retracted" to the protection banner). Finds the controller's
  entities. The master switch as a switch (`switch.toggle`), chips for
  wind and rain protection, shading and hot season (coloured while on;
  tap: their dialog), *Re-send all*; while the master switch is off, the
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
  the calendar for the whole day), Position (the cover's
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
  bold. A tap (or Enter) opens the entity's dialog.
- `shade-control-sensors-card.js`: the sensors card
  (`custom:shade-control-sensors-card`; `title`). A tile each for the
  shading season, the hot season, wind and rain protection (those the
  controller has): its state, marked in the status card's colour while
  on; each sensor behind it (`sensors`, else `sensor`) with its state,
  a tap opening its dialog; a season's `threshold` as "on from …, off
  below …" (threshold minus `hysteresis`, with the sensor's unit). A tap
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
  file): blinds are ordered the way the sun goes round, and grouped into
  facades (within 45° of north, east, south, west; only facades with
  blinds). A blind without an orientation gets its facade from `facades`:
  a label on its paced cover or its device.
- The house: the status card, full width, on every page.
- Several blinds at once: the groups card with all blinds, each floor
  (or area) and each facade; a group's row uses shade_control's group
  cover if it has exactly these blinds, else the blinds' paced covers by
  entity ID (not by area, which would reach hidden originals too, past
  the queue).
- What the rules look at: the master switch's `rule_inputs` and
  `inputs.add`, without `inputs.hide`, the blinds' sun sensors and
  entities without a state. The inputs card (`hide_sun_sensors: true`,
  the dashboard's `inputs.add` and `inputs.hide`); a tap opens the
  entity's dialog, where a helper can be switched.
- Per blind: the blind card, its name leading to the blind's own
  Decisions subview. Floors (or areas) have a large markdown title
  (`## …`, text only, full width) above their blinds, so they stand out
  from the blinds' names.
- Awnings page (only with awnings): the status card (`awnings: true`),
  the groups card with all awnings, and per awning the blind card.
- Decisions page: the status card; the sensors card and the inputs card
  (all inputs, with their rows), each across all columns; then per blind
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
  `group_by`, `order`), its pages appended unchanged but without icons,
  so all tabs show names. If it throws, the dashboard has no sun pages
  instead of failing.
- Labels in English and German (by the user's language); entity states
  are translated by Home Assistant (`formatEntityState`). The cards
  translate shade_control's fixed English texts themselves (the default
  list's row names, which are stored in English, recipe names added in
  English, rule states, reasons and the first word of `last_command`),
  longest text first. Entity names come from Home Assistant's system language.

## Group covers (`groups.py`)

On the controller's device (it has no area, so area and floor targets
don't reach them): `all_blinds` and `all_awnings` (by kind), `floor_<floor
ID>` if any blind's device area has a floor, else `area_<area ID>`, and
`facade_<north|east|south|west>`. Entity ID `cover.shade_control_<key>`,
unique ID `<entry>_group_<key>`; the floor and area groups are named after
them, the others by translation key. Only groups with blinds; awnings are
only in `all_awnings`.

- Facade: an `orientation` attribute (number, degrees from north) on the
  blind's sun sensor or another entity of its device (sun_exposure's
  *Clear-sky sun* has one); within 45° of a direction, 45° exactly goes to
  the next one clockwise. Read when the groups are made: a changed
  orientation counts after the next registry change or reload.
- Members: the paced covers (registry ID, else the one they get),
  attribute `entity_id` as Home Assistant's groups have, so its dialog
  lists them.
- State: closed only while all available members are, opening/closing
  while any is, mean position and tilt (rounded), features any member
  has, device class if all share one; unavailable while no member is.
- Commands go to the members that support them, with the caller's
  context: through the send queue, and manual commands (an override,
  cause `user` or `automation`).
- Device, area and floor registry changes recompute the groups: members
  updated, new groups added, empty ones removed from the registry.
- The dashboard opens a group's dialog from its name when the group cover
  has exactly the dashboard group's blinds.

## Season and protection attributes (`binary_sensor.py`)

For the dashboard, the controller's sensors name their inputs. Shading
and hot season: `sensor` (the entity, or null; the hot season's is the
season sensor if that's numeric and it has none of its own), and for a
numeric sensor `threshold` and `hysteresis`. Wind and rain protection:
`sensors`, the house-wide ones (a blind's extra wind sensors are in its
target sensor's `inputs`).

## Master switch attributes (`switch.py`)

- `rule_inputs`: every entity the rows of all blinds look at, sorted, each
  with the names of the rows that use it (each name once, in row order).
  From the HA conditions (*conditions*, *wait only while*, *keep only
  while*) and from the blind conditions: sun → the blind's sun sensor,
  season (unless the blind ignores it), hot → the controller's season and
  hot sensors, wind → the wind sensors (with the blind's extra ones), rain
  → the rain sensors (only for blinds with rain protection), window and
  occupied → the blind's window and occupancy sensors. Override, master
  switch and cover state aren't listed. For dashboards: house-specific
  inputs (presence, a holiday helper) without configuring them.
