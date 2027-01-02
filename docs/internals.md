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
  target is sent even if it equals it. A forced re-send whose target is
  `hold` sets it too (an override ended by a door lockout, a simulation
  ending under a hold): nothing goes out then, so the next target must
  reach the blind. Cleared by a command sent and by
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

The default is *Close*: it works on every cover. Before config entry
version 1.2 it was *Favourite position*; the migration to 1.2 stores
that for a controller that never chose one, so an existing
installation keeps shading as it did.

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

## Awnings (`blind.py`, `shading.py`, `controller.py`, `select.py`)

User docs: [Awnings](awnings.md). Nothing here applies to a blind without
awning settings: it takes the same code path as before.

**Follow the extension** (awning action `follow_extension`, setting
`extension_sensor`):

- `LiftFollower(safe_up=True)`: the safe side is further out. Out at any
  change, in only by the minimum change (`lift_change`) or to 0 (in);
  at most every `lift_interval`, a change that comes sooner made once it
  has passed. `step_up` rounds up to a multiple of the step, 0 stays 0,
  at most 100.
- A new `shade` command takes the sensor's value; unknown: the fixed
  `awning_position`. The key leaves the position out (as for the open
  limit), so a new value is followed, not re-sent.
- Limits (`furthest_out`, `least_out`; `_awning_within`): furthest caps
  every shade position (also *Fully out*, which becomes that position)
  and the paced cover's `open_cover` and positions; least raises a shade
  position above 0. `open`, `closed` and protection retract whatever the
  limits. A move beyond *furthest out* by anyone else is sent back, as a
  blind's highest position; *least out* sends nothing back. The blinds'
  `lowest_position`/`highest_position` stay blinds only.

**Motorised valance** (`valance_cover`, `valance_sensor` in % down): a
`Command` with `entity` set, queued in its own slot (`blind.id|entity`)
so it doesn't replace the awning's command; not watched for hand moves.
Its cover counts like an awning's: 0 up (in), 100 fully down (out).
Position = the sensor rounded up to the step; down at any change,
up only by a whole step or fully. While the target is `shade` with
`follow_extension` it follows (after the awning's command); for any
other target it goes to 0, queued before the awning's command (up
before in). Sensor unknown: as it is. `valance_sent` isn't stored: after
a restart the first value is sent.

**Dry after rain** (`dry_after_rain` minutes, awnings only; stored:
`wet`, `drying_until`): `_update_drying` at the start of every refresh.
While rain protection applies to the awning, it becomes wet if its cover
isn't fully in (position > 0, or without a position not `closed`), and
any drying stops. Once rain protection has ended (its hold time already
waited) and wind protection is off, `drying_until` = now + minutes; the
blind's timer ends it, and `wet` clears. Blind conditions `drying` /
`not_drying`; default row 7 (`dry_after_rain`, shade with *Fully out*)
below the modes. Wind during drying: the wind row wins, the time runs on.

**Awning rows**: default row 9 (`awnings_away`, *Nobody home: awnings
in*): blind conditions `is_awning` and `not_occupied` → open, below the
heat row (heat beats nobody home), above the sun row. `is_awning` /
`is_blind`: the kind, for rows meant for one of them (the awning rows
and recipes). Rows 7 and 9 are not re-added to an edited list.

**Blinds behind an awning** (`open_limit_awning_sensor`, `shaded_by`
covers):

- `_uses_awning_limit()`: it has `open_limit_awning_sensor`, its switch
  *Ignore the awning* is off (`ignore_awning`, stored with the blind),
  the winning row's own shade action has no `ignore_awning`
  (`row_ignores_awning`, set after each decision for target `shade`),
  and none of its `shaded_by` awnings of this controller (matched by
  cover ID, also the paced cover's public ID) is `going_in` (target
  `open`, `closed` or `protected`); an awning that isn't this
  controller's is counted (moved by hand). Then it follows
  `open_limit_awning_sensor`; otherwise, or while that is unknown,
  `open_limit_sensor`.
- The switch (`switch.<blind>_ignore_awning`) exists only for a blind
  with `open_limit_awning_sensor`. Turning it clears `follower.moved_at`
  and refreshes at once: the lift follows without the interval.
- `awning_busy`: one of its awnings is `opening`/`closing`, or has a
  command in the queue that will move it (`would_move`: not one that
  sends it where it already is, such as in while in, which no state change
  would end). Then a new `shade` command with the lift following
  the open limit isn't sent (reason "waiting for the awning in front to
  stop"), and the lift isn't followed. When it ends, `follower.moved_at`
  is cleared: the lift follows at once, without the interval. An awning's
  change of `going_in` does the same for the blinds behind
  (`awning_changed`).
- The controller keeps awnings first in `blinds`, so in one refresh round
  an awning queues its command before the blinds behind it decide.

**Suggestions** (`config_flow.suggest`): for an awning, sun_exposure's
`awning_*_clear_sky_extension` whose attribute `cover` is the cover (or
its other ID), its `…_sunshine` as the sun sensor and
`…_clear_sky_awning_needed` as the open-delay enable (if enabled), with
`valance_cover` also the `…_clear_sky_valance` sensor; then no window's
sensors. For a blind matched to a window: its `open_limit_with_awning`
and that sensor's attribute `awning_covers` as *Shaded by*. The blind's
form shows the two fields only if one of them is set. Editing a stored
blind (`_with_awning_suggestions`) fills in these suggestions while none
of its group is stored (an awning: extension, valance cover and sensor; a
blind: the two above), so a blind added before its awning gets them; a
field cleared on purpose is suggested again at the next edit.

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
  `…_raw`. Needs a cover with a unique ID, and `…_raw` must be free. Off
  by default (it renames another integration's entity): in the blind's
  form, and in both bulk-add steps a checkbox for all the covers (those
  that can't be hidden are added without). Blinds that have it on keep it.
  Turning it off, removing the blind or the integration
  gives the original its ID back and shows it; an original hidden by the
  user stays hidden. No label of shade_control's own on paced covers.
- **Settings moved with the ID:** when hiding, the paced cover's registry
  entry is made at once if it's new, and the original's voice aliases,
  labels and icon (entity registry) and its exposure to each voice
  assistant (Assist, Alexa, Google Assistant through Home Assistant Cloud)
  move to it: the `…_raw` has none left and is exposed to none, so voice
  and label targets don't find it twice. The paced cover keeps aliases and
  labels of its own (an alias list that is just its name is replaced) and
  its own icon. Showing the original again moves the paced cover's current
  ones back (changes made since included) and takes them off it; if the
  paced cover is gone with its blind or the integration, the ones moved
  (kept in the record) go back. Originals hidden before this was added
  have a record without settings: nothing is moved back for them.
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
- The season select (`select.py`, `SEASONS` in `const.py`) overrides both:
  `no_shading` (off, off), `shading` (on, off), `heat` (on, on); `auto`
  ends it. Kept in the controller's store; a store without it counts as
  `auto`. The sensors are followed underneath, hysteresis included, so
  `auto` is right at once.
- If the select changes a season, every blind decides at once, skipping
  waits and keeps (not latches); nothing is forced, so unchanged targets
  aren't re-sent. Manual overrides end as with any change of target. A
  blind's test inputs win over it.
- The actions `set_mode` and `resend` do nothing on it (the target `all`
  includes it).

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

On its own page: [Internals: dashboard](internals-dashboard.md).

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
  the next one clockwise. Read when the groups are made, again once Home
  Assistant has started, and whenever one of these entities gets or
  changes the attribute, so it doesn't matter which integration starts
  first. While it's missing (the window unavailable), the last one known
  since the start counts.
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
and hot season: `overridden` (set by the season select), `automatic` (`on`
or `off`, the season without it), `sensor` (the entity, or null; the hot season's is the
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
