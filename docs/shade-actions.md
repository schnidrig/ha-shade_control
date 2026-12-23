# Shade actions and commands

## Shade actions

What `shade` does with a cover. Set on the controller; a blind or a rule
row can have its own (see [Controller defaults](#controller-defaults)).

Blinds:

- **Close**: the default, as it works on every blind.
- **Favourite position**: the position stored in the motor.
- **Position**: a lift %.
- **Lift and tilt**: the lift, then the tilt once the blind has stopped.
  Only for covers with tilt.

Awnings: **fully out**, **favourite position**, **position** or **follow
the extension sensor** ([Awnings](awnings.md#follow-the-extension)). `open` and
`closed` both retract an awning. So an awning's mode and target are
labelled *By hand* (`manual`), *In* (`closed`), *In (open)* (`open`) and
*Out* (`shade`); the states themselves are the same as a blind's.

With *Lift and tilt*, the lift can [follow the open
limit](#lift-that-follows-the-open-limit) and the tilt can [block the
sun](#tilt-that-blocks-the-sun).

## Commands

- A command is sent when the target changes.
- It's **sent again** when you select a mode (even the same one), press a
  re-send button, turn the master switch on, or when wind or rain
  protection ends. Covers that can't confirm a command get a second
  chance this way.
- Scenes can't force a re-send. Use scripts that call
  `shade_control.set_mode` instead (see [modes](modes.md)).

### Pacing

All commands go out one after another, with a **gap between commands**
(default 2 s). Some blind controllers lose commands that come too
quickly. A cover that is unavailable gets its command when it's back.

## Controller defaults

The shade action and its settings, the shade and open delays, and what
manual moves do are set on the controller. In a blind's settings, each
one follows the controller or has the blind's own value:

- Choices have **Controller default** as their first option.
- Empty number and time fields follow the controller; the field's
  description shows the controller's value.

A blind keeps following the controller for everything you don't set on it.

<p align="center"><img src="ui-blind-shade-action.png" width="420" alt="The blind's second form, &quot;Shade action and manual override&quot;: &quot;Controller default follows the controller's setting, also when it changes later. Any other choice is set for this blind only.&quot; Shade action: Controller default, with the note &quot;Controller default: now Lift, then a tilt that blocks the sun&quot;. Manual moves: Controller default, &quot;now Override until the target changes&quot;."></p>

<p align="center"><em>A blind's own settings: both on Controller default, and each says what the controller's setting is now.</em></p>

## Tilt that blocks the sun

The slats are tilted just enough to block direct sun, so as much daylight
as possible gets in. As the sun moves, only the tilt follows it.

The blind needs a **profile angle sensor** (sun_exposure's *Profile angle*).

On the controller (each blind can differ):

- **Slat width and spacing** (default 68 and 59 mm).
- **Tilt calibration**: which tilt % gives which slat angle, as
  `angle:tilt` points. The angle is in degrees from horizontal toward
  closed. `0:100, 75:0` means horizontal at 100 % and closed at 0 %.
  Measure the angle at a few tilt positions with a phone inclinometer.
  The default fits a common blind: `-2:100, 15:75, 31:50, 54:25, 90:0`.
- **Safety margin** (default 5°): more is safer, but darker.
- **Minimum slat angle** (default: none): the slats never open further,
  against glare. 0° keeps them at most horizontal.
- **Re-tilt** in steps of 5 %, at most every 10 min, to spare the motor.
  Between steps the slats stay a little more closed than needed.

### Slats in steps

Some blind controllers turn the slats by whole motor steps instead of by
run time. Give the blind the number of **tilt steps** from open to closed
slats (the same as in the controller), on its first form under *Slats in
steps*. Then every tilt falls on a step: blocking the sun takes the next
step that is more closed, a fixed tilt the nearest one, and a re-tilt
waits until the step changes.

Steps can add up to a small error. While the blind is fully down, the
slats are therefore closed fully every few re-tilts, where the motor stops
by itself, and then tilted again: *Re-home the slats after … re-tilts*,
default 6, 0 for never.

## Lift that follows the open limit

The blind goes down only as far as needed, so that direct sun reaches at
most a given depth into the room.

- The blind needs an **open limit sensor** in % (sun_exposure's
  *Clear-sky open limit*).
- If the blind's travel doesn't match the glass, give the positions where
  its bottom edge is at the top and at the bottom of the glass.
- The blind follows in steps of 5 %, at most every 10 min.

## Position limits

Two optional limits per blind: a **lowest position** (e.g. to keep a cat
flap clear) and a **highest position** (e.g. for privacy). Set them on the
blind's first form, under *Position limits*. Only for blinds that can take
a position.

- shade_control never sends the blind below the lowest or above the
  highest position.
- Wind and rain protection still open the blind fully, unless you tick
  *also during wind and rain protection* for the highest position.
- A blind moved outside a limit by a remote or the dashboard is sent back
  at once (if the cover reports the move).
- **Only while …**: an on/off entity, e.g. an `input_boolean` for "the cat
  flap is in use". Empty: always.
