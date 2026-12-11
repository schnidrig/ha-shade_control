# Manual override

When someone moves a blind by hand, shade_control leaves it alone for a
while instead of moving it straight back.

## What counts as manual

Any move shade_control didn't make: the dashboard, a voice command,
another automation, a command through the [paced cover](paced-covers.md),
or a remote, if the cover reports remote presses (with one-way radio it
often can't).

Moves don't count while the cover is unavailable, wind or rain
protection is on, or the mode is `manual`. With the master switch off
they do, so the simulation shows what they would do.

## Minimum move

A move starts an override only once the blind has moved far enough: by
the **minimum position change** (default 15 %) or the **minimum tilt
change** (default 50 %). Small nudges add up. So *close* then *stop* on a
remote, to lower a blind a little, doesn't start one.

Raising a blind that a row [keeps down until raised by
hand](rules.md#keep-until-raised-by-hand) starts no override: the rules
decide at once.

## What happens

The blind gets no commands until the override ends.
`binary_sensor.<blind>_override` is on meanwhile. Wind and rain protection
still act.

## When it ends

You choose, on the controller or [per blind](shade-actions.md#controller-defaults):

- **When the target changes** (default): for example when the sun comes or
  goes, or a time row starts. The new target is sent.
- **After some minutes**, or **at a time of day** (e.g. 07:00 the next
  morning). The target is then sent again.

Setting a mode, a re-send and `button.<blind>_override_reset` always end
it. An override survives a restart.

For covers whose state is only a guess, choose *Manual moves: Ignore
them*.
