# Manual override

When someone moves a blind by hand, shade_control leaves it alone for a
while instead of moving it straight back.

## What counts as manual

A change of the cover's state or position that shade_control didn't cause:

- a dashboard tap or a voice command (the change carries a user),
- another automation or script (it carries a foreign parent context),
- a remote press that the cover reports (if the blind controller can see the
  remotes; with one-way radio, it often can't),
- a command through the blind's [paced cover](paced-covers.md): shade_control
  sends it, but the changes it causes count as manual, with the cause `user`
  or `automation`.

shade_control records each command it sends. Changes in that command's
context are its own. Changes without any context, within the **travel time**
after its last command (default 120 s) and heading towards that command's
end state (a position going the other way never is), are its own too: some controllers update state and position on
their own timer while a blind moves. After a favourite-position command (no known end state), every
context-less change within the travel time counts as its own. Changes while
the cover is unavailable, the first state after it comes back, and changes
while the master switch is off, while protected or in mode `manual` don't
count.

## Minimum move

A manual change starts an override only once the blind is far enough from
where it was last left: where shade_control's own command took it, or where
the last counted move did. Position and tilt each have their own threshold:
the **minimum position change** (default 15 %) and the **minimum tilt change**
(default 50 %); either one is enough. Smaller nudges add up: three taps of
5 % in position start one. A state change alone (`closing`) doesn't count;
for a cover without position or tilt, ending up open after closed (or the
other way round) does. 0: every change of that value counts.

Remote presses and paced cover commands are judged the same way, by how far
the blind actually moves: *close* then *stop* to lower it a tad doesn't
start an override.

A move **up** that ends a row's [latch](rules.md#keep-until-raised-by-hand)
(*Keep until raised by hand*) starts no override: the rules decide at once.

## What happens

The blind condition *Override active* turns on, so the row "Override
active → hold" applies: no commands for that blind.
`binary_sensor.<blind>_override` is on, with `since`, `until` and `cause`
(`user`, `automation` or `remote`). Wind protection still acts.

A blind with [position limits](shade-actions.md#position-limits) moved
outside them is sent back to the limit straight away; the override starts
all the same.

## When it ends

A controller setting, [overridable per blind](shade-actions.md#controller-defaults):

- **When the target changes** (default): shade_control keeps computing the
  target as if the override row weren't there. When that target differs from
  the one at the time of the manual move (the sun comes or goes, a time row
  starts, wind or rain protection starts), the override ends and the new target is
  sent.
- **After N minutes**, or **at a time of day** (e.g. 07:00 the next
  morning). The target is then re-sent.
- Always: `set_mode` (also with `send: false`, which ends the override
  without moving the blind), `resend`, the re-send buttons and
  `button.<blind>_override_reset`.

An override survives a restart, with its end condition. Detection can be
turned off on the controller or per blind (for covers whose state is only an
assumption): *Manual moves: Ignore them*.

In the settings, one choice says what manual moves do (ignore them, or
pause until the target changes, for N minutes or until a time of day); the
next step asks only for the minutes or the time, the minimum position
and tilt changes and the travel time.
