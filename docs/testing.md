# Test mode

Test mode shows what a blind does when some of its inputs are different. You
set inputs by hand and see the target, the row that set it, the command and the
state of every row. Inputs you don't set keep their real values.

**Shade Control > Configure > Test a blind**, then pick the blind.

The form opens with the current sensor values and what the rows give
with them: target, the row that set it, command and every row, before you change
anything.

## Simulate or execute

- **Simulate** (the default): the blind works out what it would do now.
  Nothing is sent, and the blind carries on as before.
- **Execute on the blind**: the blind itself runs on the test inputs and
  sends its commands through the normal queue, with the usual pause between
  commands. Starting re-sends the target. Later changes send only what
  changed, as usual. The target sensor has a `test` attribute while the
  test runs.

An executed test ends when you tick *End the test*, when you close the
dialog, 30 minutes after its last change, or when Home Assistant restarts or
the integration reloads. The blind then goes back to its real inputs and
re-sends its real target.

While a test is executed, moving the blind by hand doesn't start a
[manual override](manual-override.md), and real wind and rain protection
always count: a test can switch them on, but not off. A simulation can
switch them off.

## Inputs

| Input | Values |
|---|---|
| Sun sensor | live, on, off, unknown (unknown holds) |
| Window open | live, on, off, unknown (unknown holds) |
| Shading season, hot season | live, on, off |
| Wind protection, rain protection, master switch, manual override | live, on, off |
| Occupied | live, on, off |
| Shade delay only while, open delay only while | live, on, off |
| Lowest position only while, highest position only while | live, on, off (on: the limit applies; only matters for a blind with one) |
| Mode | live, or a mode (the blind's real mode is kept) |
| Profile angle, open limit | empty (live), or a value; for blinds, not awnings, with or without the sensors |

The seasons, wind and rain protection and the master switch change only for
the tested blind. The controller's entities keep their real values. Rain
protection on only counts for a blind set to *Protect from rain*, as it
does live. The window, the room, the profile angle and the open limit can be set for
a blind without their sensors too, to try rows and shade actions before
the sensors are in.

A blind with *Ignore shading season* still meets *In shading season* rows
when the test sets the shading season off (see
[Wind, rain, seasons and master switch](wind-and-season.md)).

## Forcing rows

Home Assistant conditions (time, presence, calendar, sun) read the real
states, so a test can't change what they see. Instead, force a row's result:
*Rows forced true* count as met, *rows forced false* as not met, whatever
their conditions say. The trace marks them with `(test: true)` or
`(test: false)`.

## Waits and keeps

The test goes on from the rows' current states, so waits and keeps count
as they would: switching the sun sensor off in a test shows the *Sun: shade* row
`leaving` until the open delay ends. Tick *Skip waits and keeps* to see the
result straight away.

The same goes for [tilt that blocks the sun and lift that follows the open
limit](shade-actions.md): in an executed test, a new profile angle or open
limit is followed only after the re-tilt or lift interval (default 10 min).
With *Skip waits and keeps* it is followed at once. The step (minimum
change) still applies: the tilt and position are rounded down to it.

The test uses the saved settings and rule list. Save changes made elsewhere
in the options before testing them.
