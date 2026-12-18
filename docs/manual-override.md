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

Moves that follow each other with less than 5 seconds in between are one
move, judged once the blind has stood still for 5 seconds: from where it
started to where it ended up. So a remote's wheel that stops off the
mark, and the correction after it, count as one move. The manual override
starts 5 seconds after the blind stops.

A blind's slats turn fully whenever it goes up or down. So the slats
count only when the blind moved less than 3 % in position: raising a
blind by 5 % counts as a 5 % move, not as a slat change.

Raising a blind that a row [keeps down until raised by
hand](rules.md#keep-until-raised-by-hand) starts no override: the rules
decide at once.

A move while the target is already **hold** starts no override if the
override would end when the target changes (the default): the hold
already leaves the blind alone, and a new target would end the override
anyway. The target sensor then still names the row that holds. With an
end after some minutes or at a time of day, the move starts an override
as usual, so the blind stays where it was left after the hold ends.
Without one, the target that follows the hold is always sent, even if it
is the same as the last command (say "open" before the night, lowered by
remote during it, "open" again in the morning).

## What happens

`binary_sensor.<blind>_override` turns on. The default row *Manual
override* then holds the blind (target hold): it gets no commands until
the override ends. Only the rows above it still act: wind and rain
protection.

## Seeing the moves

Every move by hand is recorded, also one that starts no override: who
moved the blind, from where to where (position and slats), and what it
led to (a manual override, the end of a hold, less than the minimum
change, and so on). The [dashboard](dashboard.md) shows it in
the log, as marks on the timeline's position line, and on the blind's
card while its manual override is on.

![The log of the Office on the Decisions page, newest first. 10:30: target Hold (send nothing), row 4 Manual override, no command. 10:30: moved by hand (switch or remote) from 0 to 30 % open, manual override until the next target change. 10:25: the blind closed. 10:15: target Shade, row 12 Sun: shade, re-sent: shade, tilt to block the sun. 10:15: manual override ended. 08:15: target Hold, row 4 Manual override. 08:15: target Open, row 13 Otherwise open, sent: open. 08:15: moved by hand (dashboard or app) from 0 to 100 % open, manual override until the next target change. 07:34: target Hold, row 10 Down at dawn: keep until raised.](manual-override-log.png)

*A morning in the Office's log: two moves by hand, each with what it led
to. The first override ended at 10:15, when the sun came and the target
changed to Shade.*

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
