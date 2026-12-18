# Dashboard

Shade Control comes with a ready-made dashboard. Add a dashboard under
**Settings > Dashboards > Add dashboard** and pick **Shade Control**.
Nothing to install, and it follows blinds and awnings being added, renamed
or moved.

## The pages

### Blinds

For everyone in the house:

- the master switch, wind and rain protection, the seasons and *Re-send
  all*; while the master switch is off (a simulation), a banner with a
  button to turn it on; while protection is on, until when;
- how many blinds are open, partly open or closed, and open, stop and
  close for all blinds, each floor and each facade (tap a group's name
  for its position and slats). The facades come from
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure) windows,
  or [from labels](#options). These moves count as moves by hand;
- the entities your rules look at, such as presence or a holiday helper;
- a card per blind: its target and why, the sun (with sun_exposure also
  until when, or when next, the view out of the window, folded away on a
  phone, and a bar of today: when the sun shone in, when clouds kept it
  out and when it can still come), a drawing of the blind with open, stop
  and close, the slats, the mode as buttons, the
  [manual override](manual-override.md) after a move by hand (who moved
  it and from where to where, with *End*) and any errors.

### Awnings

If you have awnings: the same house card (its banner says when wind or
rain protection keeps them in), retract, stop and extend for all awnings,
and a card per awning.

### Decisions

Why each blind has its target:

- every rule row and its state, the winning row marked, what is pending,
  the last command and the entities it looks at;
- a button to send the target again and, for admins, buttons to edit the
  controller's or the blind's rules (they open the rule list in the
  integration's settings; closing it comes back);
- the day as lanes: the target, sunshine, the clear-sky sun with the rest
  of the day as forecast, and the position, with a mark for each move by
  hand (tap it for the details);
- the log: what changed, with the row and reason, the commands sent, each
  move by hand (who, from where to where, and what it led to), mode
  changes and moves (tap a line for the entity's own dialog).

‹ and › go back to earlier days (tap the date to pick one), the lanes and
the log together. At the top: the sensors behind the seasons and
protection, and the entities your rules look at, with the rows using them.
Tap a blind's name on the other pages to see only that blind.

### sun_exposure pages

With [sun_exposure](https://github.com/schnidrig/ha-sun_exposure)
installed, its pages follow: today's sun, the views out of the windows
and the sunshine detectors.

## Options

To change the dashboard, edit it, then open the raw configuration editor.
Every option can be left out.

```yaml
strategy:
  type: custom:shade-control
  columns: 3          # the most blinds side by side
  group_by: floor     # floor, area or none
  facades:            # without sun_exposure: facades by label
    east: label_east
    west: label_west
  inputs:
    hide: [binary_sensor.not_worth_showing]
    add: [person.alex]  # behind zone.home, say
  sun:                # options for sun_exposure's pages
    order: name
```

- `columns`: how many blind cards side by side, at most.
- `group_by`: the blinds are grouped by the floor of their area, or by
  the area if no area has a floor. `none` puts them all together.
- `facades`: which blinds face which way, by label, for the facade
  groups. Only needed for blinds without a sun_exposure window, which
  knows the direction it faces.
- `inputs`: the entities shown as what the rules look at. `hide` leaves
  some out; `add` shows more, such as the people behind a `zone.home`
  your rules look at.
- `sun`: passed on to sun_exposure's pages, with
  [the options of its dashboard](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/dashboard.md).

The blinds are in the order the sun goes round the house when they have a
sun_exposure window, else by name.

## Cards on your own dashboards

The cards work on your own dashboards too: *Add card*, then search for
*Shade Control*. Cards for one blind take its
[paced cover](paced-covers.md); they find the blind's other entities
themselves. Commands from the cards go through the paced covers, so they
keep the gap between commands and count as moves by hand.

### Blind

A blind's card, as on the Blinds page.

```yaml
type: custom:shade-control-blind-card
blind: cover.living_room
name: Living room                          # optional
navigation_path: /shade-control/decisions-living-room  # optional: where the name leads
```

Without `navigation_path`, a tap on the name opens the target's dialog.
On the Shade Control dashboard, each blind has its own Decisions page,
`decisions-<blind>`, where its name leads.

### Groups

Open, stop and close for several blinds at once, and how many of them are
open, partly open or closed.

```yaml
type: custom:shade-control-groups-card
title: Several blinds at once           # optional
groups:                                 # optional: all groups by default
  - cover.shade_control_all_blinds
  - name: Bedrooms
    covers: [cover.bedroom_1, cover.bedroom_2]
```

A group is a [group cover](paced-covers.md#group-covers), or a name and
a list of paced covers.

### House

The master switch, wind and rain protection, the seasons and *Re-send
all*, as at the top of the Blinds page.

```yaml
type: custom:shade-control-status-card
awnings: true   # optional: the protection banner says the awnings are in
```

### Rule inputs

The entities your rules look at, each with its state and the rows that
use it, marked while one of those rows decides for a blind.

```yaml
type: custom:shade-control-inputs-card
title: What the rules look at   # optional (false: no title)
rows: true                      # optional: the rows using each entity
hide_sun_sensors: false         # optional: leave out the blinds' sun sensors
add: [sensor.outdoor]           # optional: more entities
hide: [sun.sun]                 # optional: entities left out
```

### Sensors

The sensors behind the shading season, the hot season, and wind and rain
protection, with the seasons' thresholds.

```yaml
type: custom:shade-control-sensors-card
title: Sensors for seasons and protection   # optional (false: no title)
```

### Why

Why a blind has its target: every rule row and its state, the reason,
what's pending, the last command and the inputs, with *Re-send*.

```yaml
type: custom:shade-control-why-card
blind: cover.living_room
name: Living room   # optional
```

### Timeline

A blind's day as lanes: the target, sunshine, the clear-sky sun and the
position, with a mark for each move by hand.

```yaml
type: custom:shade-control-timeline-card
blind: cover.living_room
start: 5    # optional: the first hour shown, default 0
end: 22     # optional: the last hour shown, default 24
```

### Log

What happened at a blind, newest first: target changes with their row and
reason, commands sent, moves by hand and mode changes.

```yaml
type: custom:shade-control-log-card
blind: cover.living_room
hours: 24   # optional: how far back
```

The timeline and log cards of the same blind go back to earlier days
together.
