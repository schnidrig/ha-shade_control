# Shade actions and commands

## Shade actions

What `shade` means for a cover. A controller default, overridable per blind
and per rule row (see [Controller defaults](#controller-defaults)).

Blinds:

- **Favourite position** (`stop_cover`): the position stored in the motor,
  which many one-way radio motors move to when they get stop while standing
  still. Doesn't drift.
- **Close** (`close_cover`).
- **Position** (`set_cover_position`): a lift %.
- **Lift and tilt**: lift first (`close_cover` for 0 %, else
  `set_cover_position`), then, once the cover has stopped moving,
  `set_cover_tilt_position`. Offered only for covers that support a tilt
  position.

Awnings: **fully out** (`open_cover`), **favourite position** or **position**. `open` and
`closed` both retract an awning; only `shade` extends it.

A blind can have [position limits](#position-limits): then nothing
shade_control sends takes it lower or higher.

The lift can **follow the open limit** and the tilt can **block the sun**;
see below. In the settings these are part of the shade action, e.g.
*Lift following the open limit, then a tilt that blocks the sun*. The next
step asks only for the values that choice needs: the lift position for a
fixed lift, the tilt for a fixed tilt, and the settings below for the
other two.

## Commands

- A command is sent when the target changes. The comparison is with the
  last command sent, including the whole shade action (a changed tilt %
  counts as new).
- A command is **always re-sent** when you select a mode (even the same
  one), call `set_mode` or `resend`, press a re-send button, turn the master
  switch on, or when wind or rain protection clears. One-way covers can't confirm a
  command, so the re-send is the safety net.
- `set_mode` with `send: false` sends nothing: the blind is taken as it
  is, and its new target counts as sent. See
  [modes](modes.md#without-sending-send-false).
- After a restart, a command is sent only if the target differs from the
  last command before it. shade_control decides only once Home Assistant has
  started (all entities exist).
- Scenes can't force a re-send: Home Assistant skips a select that already
  has the target value. Use scripts that call `shade_control.set_mode`
  instead.

### Pacing

All commands of the controller go through **one queue**, one after another,
with a **pause between commands** (default 2 s, 0–10 s). Some blind
controllers lose commands that come too quickly. If a cover is unavailable, its command is
skipped and logged, and the target is sent when the cover comes back.

Each blind's [paced cover](paced-covers.md) sends through the same queue,
so cover groups and area or floor targets get the pause too.

## Controller defaults

The shade action, positions, the settings of block the sun and the open
limit (all but their sensors), shade and open delays and manual override
settings are set on the controller and can be set per blind. In a blind's
settings, each one either follows the controller or is the blind's own:

- Choices (shade action, manual moves) have **Controller default** as their
  first option.
- Number and time fields show only the blind's own value. **Empty** follows
  the controller; the field's description names the controller's current
  value.

Only the blind's own values are stored, also one that happens to equal the
controller's. Everything else follows the controller, also when it changes
later. Saving the controller's settings reloads the blinds; a blind in
`shade` whose shade action changed gets the new command.

## Tilt that blocks the sun

A variant of *Lift and tilt*: the slats are tilted just enough to block
direct sun, so as much daylight as possible gets in.

For horizontal slats of width **w** and spacing **s** (vertical distance
between two slats), direct sun at profile angle **ε′** is just blocked at the
cut-off angle

**β = arcsin((s / w) · cos ε′) − ε′** (degrees from horizontal).

High sun gives β ≤ 0: horizontal slats suffice, and slats that open
beyond horizontal open further, as far as the calibration goes. If (s/w) · cos ε′ > 1, even
closed slats can't block it: the slats close fully. The formula assumes flat
slats; the safety margin covers curved ones. The profile angle is defined in
[sun_exposure's math notes](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/math.md).

Per blind (asked once the blind's shade action blocks the sun):

- **Profile-angle sensor**: any numeric sensor in degrees (sun_exposure's
  *Profile angle* sensor, once it exists, or a template on `sun.sun`).

The rest is a [controller default](#controller-defaults), in the second step
of the controller's shade action, and each blind can differ:

- **Slat width and spacing** (default 68 and 59 mm).
- **Tilt calibration**: which tilt % gives which slat angle, as
  `angle:tilt` points. The angle is in degrees from horizontal towards
  closed; slats that open beyond horizontal have a negative angle there.
  `0:100, 75:0` means horizontal at 100 % and closed at 75° and 0 %. With
  many controllers the tilt % follows motor run time, not angle: measure
  the angle at a few tilt positions with a phone inclinometer, and add
  points where it doesn't change evenly. The default, measured on a common
  blind, is `-2:100, 15:75, 31:50, 54:25, 90:0`: the slats open 2° beyond
  horizontal at 100 %. Block the sun opens them as far as the calibration
  goes.
- **Safety margin** (default 5°): degrees added to the cut-off angle, so no
  direct sun slips through (curved slats, a tilt that isn't exact). More is
  safer, but darker.
- A **minimum slat angle** (default −90°: none): the slats never open
  further (against glare from the bright sky). 0° keeps them at most
  horizontal.
- **Re-tilt** in steps of 5 % and at most every 10 min: each re-tilt runs
  the motor, and a controller that estimates the tilt from run time drifts
  a little with each run. The tilt is rounded down (more closed) to a
  multiple of the step, so between steps the slats are a little more closed
  than needed rather than letting sun through. That matters when the sun
  sinks while the blind shades (windows facing west, in the afternoon):
  without it, a 5 % step near closed is about 7° with the default
  calibration, more than the margin. More closed goes from any change, more
  open only from a whole step.

The lift goes down once (the tilt sequence); then only the tilt follows the
sun, never the lift. Profile angle unknown: keep the
tilt.

## Lift that follows the open limit

A variant of the lift (*Position* or *Lift and tilt*): the blind goes down
only as far as needed so that direct sun reaches at most a given depth into
the room.

- **Open-limit sensor**: any numeric sensor in %, "how much of the glass,
  from the bottom, may stay uncovered" (100 = nothing to cover). sun_exposure
  is to provide a *Clear-sky open limit* sensor; shade_control does no window
  geometry.
- Cover position = open limit, if the blind's travel matches the glass
  (the default: 100 % at the top of the glass, 0 % at the bottom).
  Otherwise give the positions at which the blind's bottom edge is at the
  top and at the bottom of the glass; shade_control interpolates between
  them. 100 % always opens fully (and sends no tilt).
- Only while the blind is in `shade`. The open limit is geometry, so there
  is nothing to wait out: the blind follows it up and down in steps of 5 %
  and at most every 10 min. A change that comes sooner is made once the
  10 min have passed. The position is rounded down to a multiple of the
  step, so the blind lags on the side that keeps the sun out: down goes
  from any change, up only from a whole step (or to fully open).
- Sensor unknown: keep the position.
- The sensor is set per blind; the glass positions, the change and the
  interval are [controller defaults](#controller-defaults), in the second
  step of the controller's shade action, and each blind can differ.
- With *Lift and tilt*, every lift move is followed by the tilt again
  (moving the lift resets the slats). Combines with "block the sun".

## Position limits

Two per-blind limits, each optional: a **lowest position** (e.g. so that a
cat flap under the blind stays clear) and a **highest position** (e.g. for
privacy, or because something is in the way when the blind is fully up).
Both are cover positions (0 = closed, 100 = open), not shares of the glass:
move the blind there once and check. Set them on the blind's first form,
under *Position limits*. If both are set, the lowest must be below the
highest.

- **Only for blinds that can take a position** (`set_cover_position`), not
  for awnings. A blind whose cover can't is refused in the form. If its
  cover changes later, a blind with a lowest position opens instead of
  closing; one with only a highest position closes.
- **Lowest position:** `closed` and the shade actions *Close* and
  *Favourite position* send the lowest position instead (the favourite
  position is stored in the motor, so nobody can check it is high enough).
  A lift below it, fixed or following the open limit, is raised to it.
- **Highest position:** `open` sends the highest position instead. A lift
  above it, fixed or following the open limit (whose 100 % becomes the
  highest position), is lowered to it; with *Lift and tilt* the tilt is
  then sent too, as the blind isn't fully up.
- **Wind and rain protection** ignore the lowest position (raising never
  hurts). For the highest position you choose: *also during wind and rain
  protection* off (default) opens fully, as without a limit, which suits a
  limit for privacy; on stops protection at the highest position too, for
  a limit that protects the blind itself.
- **Moves outside the limits by anyone else**, a remote, a dashboard or
  another automation, are sent back to the limit straight away, in every
  mode, with the master switch off, during a manual override and during a
  test (while protected, the highest position only counts if it applies
  then). Many remotes have no way to stop at a given position, so this is
  how "close" from a remote ends above the cat flap. It only works if the
  cover reports the move (with one-way radio, the blind controller has to
  see the remote). The move still starts a manual override as usual.
- **Only while …** (optional, one per limit): an on/off entity, e.g. an
  `input_boolean` for "the cat flap is in use". The limit applies while it
  is on or unknown; empty means always. When it changes, a blind whose
  command the limit affects gets its command again, and a blind outside
  the limit when it turns on is sent back.

The trace shows *not below the lowest position* or *not above the highest
position* when a limit changed a command.
