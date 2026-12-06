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

A blind can have a [lowest position](#lowest-position): then nothing
shade_control sends takes it lower.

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

## Controller defaults

The shade action, positions, shade and open delays and manual override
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

High sun gives β ≤ 0: horizontal slats suffice. If (s/w) · cos ε′ > 1, even
closed slats can't block it: the slats close fully. The formula assumes flat
slats; the safety margin covers curved ones. The profile angle is defined in
[sun_exposure's math notes](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/math.md).

Per blind (asked once the blind's shade action blocks the sun):

- **Profile-angle sensor**: any numeric sensor in degrees (sun_exposure's
  *Profile angle* sensor, once it exists, or a template on `sun.sun`).
- **Slat width and spacing** (mm).
- **Tilt calibration**: which tilt % gives which slat angle, as
  `angle:tilt` points. The angle is in degrees from horizontal towards
  closed. `0:100, 75:0` means horizontal at 100 % and closed at 75° and
  0 %. With many controllers the tilt % follows motor run time, not angle:
  measure the angle at a few tilt positions with a phone inclinometer, and
  add points where it doesn't change evenly.
- **Safety margin** (default 5°): degrees added to the cut-off angle, so no
  direct sun slips through (curved slats, a tilt that isn't exact). More is
  safer, but darker.
- An optional **minimum slat angle**: the slats never open further (against
  glare from the bright sky).
- **Re-tilt** only from a change of at least 5 % and at most every 10 min: each
  re-tilt runs the motor, and a controller that estimates the tilt from run
  time drifts a little with each run.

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
- Cover position = open limit, if the blind's travel matches the glass.
  Otherwise give the positions at which the blind's bottom edge is at the
  top and at the bottom of the glass; shade_control interpolates between
  them. 100 % always opens fully (and sends no tilt).
- Only while the blind is in `shade`. The open limit is geometry, so there
  is nothing to wait out: the blind follows it up and down, but only from a
  change of at least 5 % (except to fully open) and at most every 10 min
  (both configurable). A change that comes sooner is made once the 10 min
  have passed.
- Sensor unknown: keep the position.
- With *Lift and tilt*, every lift move is followed by the tilt again
  (moving the lift resets the slats). Combines with "block the sun".

## Lowest position

A per-blind limit: the blind never goes lower than this cover position
(0 = closed), e.g. so that a cat flap under it stays clear. Set it on the
blind's first form, under *Window, presence and lowest position*.

- **Only for blinds that can take a position** (`set_cover_position`), not
  for awnings. A blind whose cover can't is refused in the form; if its
  cover changes later, shade_control opens it instead of closing it.
- `closed` and the shade actions *Close* and *Favourite position* send the
  lowest position instead (the favourite position is stored in the motor,
  so nobody can check it is high enough). A lift position below it, fixed
  or following the open limit, is raised to it; with *Lift and tilt* the
  tilt follows as usual. `open` and protection aren't affected.
- **Moves below it by anyone else**, a remote, a dashboard or another
  automation, are sent back up to the lowest position straight away, in
  every mode, with the master switch off, during a manual override and
  during a test. Many remotes have no way to stop at a given position, so
  this is how "close" from a remote ends above the cat flap. It only works
  if the cover reports the move (with one-way radio, the blind controller
  has to see the remote). The move still starts a manual override as usual.
- **Only while …** (optional): an on/off entity, e.g. an `input_boolean`
  for "the cat flap is in use". The limit applies while it is on or
  unknown; empty means always. When it changes, a blind that is closed or
  shading gets its command again, and a blind that is below the limit when
  it turns on is sent up.
- The limit is the cover's position, not a share of the glass. Move the
  blind there once and check that the flap is clear.

The trace shows *not below the lowest position* when the limit changed a
command.
