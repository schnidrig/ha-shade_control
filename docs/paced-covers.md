# Paced covers

Home Assistant's cover groups, area and floor targets, labels and voice
send to every cover at once. Some blind controllers lose commands that come
too quickly. shade_control sends its own commands one after another, with a
[gap between them](shade-actions.md#pacing).

So each blind has a **paced cover**: it shows the original cover's state
and sends its commands through shade_control's queue. Use it wherever you
used the original, and every command gets the gap.

Stop is sent at once. A move made through the paced cover counts as a
[manual move](manual-override.md), like a wall switch.

## Hide the original cover

A checkbox in the blind's settings, and for all the covers when adding
several blinds; off by default.

**On:** the paced cover takes the original's ID (`cover.living_room`), and
the original is renamed to `cover.living_room_raw` and hidden. Its voice
aliases, labels, icon and voice assistant exposure move to the paced
cover. Dashboards, automations, voice, labels, groups, area and floor
targets all go through the queue without changes. The original needs to be
renameable in the UI.

**Off:** the original keeps its ID, and the paced cover is
`cover.living_room_wrapper`. Area and floor targets then reach both
covers. To move a group paced, use a [group cover](#group-covers).

Turning it off, or removing the blind, gives the original its ID back,
and its aliases, labels, icon and exposure (with any changes you made on
the paced cover meanwhile).

## Group covers

shade_control also makes one cover for several blinds, on its own device:

- **All blinds** and **All awnings**;
- **each floor** (or, if no blind's area has a floor, each area), from
  the blinds' devices;
- **each facade** (north, east, south, west), if the blind's sun sensor
  comes from a device that knows its orientation, as a
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure) window does.

A group cover is open while any of its blinds is, shows their mean
position and slats, and passes every command on to their paced covers:
paced, and a move by hand like any other. It follows blinds moving to
another area or floor.

## What isn't paced

Remotes, wall switches and the cover's own app talk to the motor directly.
