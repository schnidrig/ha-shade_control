# Paced covers

Home Assistant's own grouping is good and well known: cover groups, area
and floor targets, labels, the area dashboard, voice. But it sends to every
cover at once, and some blind controllers lose commands that come too
quickly. shade_control already sends its own commands through one queue,
with a [pause between them](shade-actions.md#pacing).

So each blind has a **paced cover**: a cover entity that shows the original
cover's state and sends its commands through that queue. Use it wherever you
used the original, and HA's grouping gets the pause between commands.

## What it does

- **State:** the original's state, position, tilt, features and device
  class. Unavailable while the original is. The attribute `original` names
  the original cover.
- **Open, close, position, tilt:** queued. A new command for a blind
  replaces one still waiting for it.
- **Stop:** sent at once, past the queue, and drops anything still waiting
  for that blind. A stop that waits behind other blinds is no use.
- **Position limits:** as for the rules' commands. With a lowest position,
  close goes to the limit; with a highest one, open goes to that.

A command through the paced cover is a person's or an automation's, not the
rules'. So the move it causes starts a [manual override](manual-override.md),
as a wall switch would, with the cause `user` or `automation`. It doesn't change the
blind's mode. Where a manual move wouldn't start an override (mode
`manual`, override off for the blind, the master switch off, while
protected, a move smaller than the
[minimum](manual-override.md#minimum-move)), the command is still sent,
and the rules' next target change moves the blind again.

## Hide the original cover

A checkbox in the blind's settings.

**On:** the original is renamed `cover.living_room` → `cover.living_room_raw`
and hidden, and the paced cover takes the ID `cover.living_room`.

- Everything that used the cover (dashboards, automations, scripts, voice,
  cover groups) goes through the queue without changes.
- Area and floor targets, labels and the area dashboard skip hidden
  entities, so they reach only the paced cover.
- The original's history moves to `…_raw`; the paced cover's starts then.
- Needs a cover with a unique ID (one you can rename in the UI), and the ID
  `…_raw` must be free.

**Off:** the original keeps its ID, and the paced cover is
`cover.living_room_wrapper`. Area and floor targets reach **both** covers:
the original at once, unpaced, and the paced cover through the queue. To
operate a group paced, make a **cover group** helper of the paced covers
(*Settings > Devices & services > Helpers > Create helper > Group > Cover
group*), or put a label of your own on them.

The checkbox is on for new blinds (where the cover can be hidden) and off
for blinds added before paced covers existed.

Turning it off, removing the blind or removing the integration gives the
original its ID back and shows it again; the paced cover moves to
`…_wrapper` (or goes, with its blind). An original you hid yourself stays
hidden.

The other entities of a blind keep the name people know the cover by:
`select.living_room_mode`, also while the original is `…_raw`.

## Renames

A blind follows renames of its original cover: rename it in the UI, and the
blind's cover setting changes with it. The paced cover keeps its ID.

## What isn't paced

Remotes, wall switches and the cover's own app talk to the motor directly.
So does anything that still uses the original cover (with the original
shown).
