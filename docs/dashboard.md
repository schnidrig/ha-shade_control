# Dashboard

Shade Control comes with a ready-made dashboard. Add a dashboard under
**Settings > Dashboards > Add dashboard** and pick **Shade Control**.
Nothing to install, and it follows blinds and awnings being added, renamed
or moved.

## The pages

### Blinds

For everyone in the house:

![The top of the Blinds page. The house card: Automation on, wind and rain protection off, shading season and hot season on, Re-send all. Below it, "Several blinds at once": all blinds (9 blinds, 3 open, 6 closed), the ground floor, the first floor and the north, east, south and west facades, three side by side, each with open, stop and close.](dashboard-blinds-top.png)

- the master switch, wind and rain protection, the seasons and *Re-send
  all*; while the master switch is off (a simulation), a banner with a
  button to turn it on; while protection is on, until when. Tap *Season*
  to [set the season by hand](wind-and-season.md#setting-the-season-by-hand);
- how many blinds are open, partly open or closed, and open, stop and
  close for all blinds, each floor and each facade (tap a group's name
  for its position and slats). The facades come from
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure) windows,
  or [from labels](#options). These moves count as moves by hand;
- a card per blind, [described below](#the-blind-card).

#### The blind card

![The card of the Office blind, with numbered markers on the right. 1: the name "Office" with an arrow, and the target "Hold (send nothing)" in a grey chip. 2: "Row 4. Manual override". 3: a sun icon and "Sun now". 4: the view out of the window, with today's sun path and the sun on it, and a button to enlarge it. 5: a bar of today, amber where the sun shone in, hatched where the clear-sky sun is still to come, with a line for now. 6: a drawing of the blind, 30 % open, with buttons for up, stop and down. 7: the slats at 35 %, a slider, buttons to open and close the slats, and "set by the rules: just enough to block the sun". 8: the mode as buttons, Manual, Open, Closed, Shade and Auto, with Auto selected. 9: "Moved by hand (switch or remote): 0 → 30 % open. Manual override until the target changes", with an End button.](dashboard-blind-card.png)

1. **Name and target.** The chip says what the rules want for the blind
   now: *Open*, *Closed*, *Shade*, *Protected* or *Hold (send nothing)*.
   While the master switch is off, the chip and the card's border are
   dashed: the target is only simulated. Tap the name for the blind's
   own [Decisions](#decisions) page (on your own dashboards, for the
   target's dialog).
2. **The row** that set the target, with its number in the
   [rule list](rules.md).
3. **The sun** at the window, from the blind's sun sensor: *Sun now* or
   *No sun now*. With sun_exposure it also says until when the sun stays
   (*Sun now, until 13:25*) or when it comes next (*Next sun 14:00*).
4. **The view out of the window**, with sun_exposure: today's sun path
   and where the sun is now. Tap it to see it larger. On a phone it's
   folded away behind *View out of the window*. An awning that follows
   sun_exposure has none; its sun line and bar of today count the sun on
   any of its windows and areas ([Awnings](awnings.md)).
5. **Today**, with sun_exposure: amber where the sun shone in, pale where
   it could have but clouds kept it out, hatched where the clear-sky sun
   is still to come. The line is now.
6. **The blind**, drawn as far down as it is, with the position as text,
   and up, stop and down. These buttons go through the blind's
   [paced cover](paced-covers.md), so they count as a move by hand.
7. **The slats**, for blinds that tilt: how far open they are, a slider,
   and buttons to open and close them. *Set by the rules: just enough to
   block the sun* means the rules turn the slats with the sun, here to
   35 %. Moving them yourself is a move by hand too.
8. **The mode.** Tap one to set it. Choosing a mode always sends its
   target again, even the mode the blind already has.
9. **The manual override**, while one is on: who moved the blind, from
   where to where, and until when the override lasts. *End* ends it, and
   the rules take over again.

Errors show at the bottom of the card, for example a condition in a row
that isn't valid.

An awning's card looks the same, without slats: it reaches out instead
of down, with retract, stop and extend, and its [modes](awnings.md#the-awnings-modes)
are *By hand*, *In*, *Out* and *Auto*. A blind behind an awning has the
button [*Ignore the awning*](awnings.md#blinds-behind-an-awning) below
its modes. An awning with a [motorised valance](awnings.md#motorised-valance)
has a row for the valance, with up, stop and down.

### Awnings

If you have awnings: the same house card (its banner says when wind or
rain protection keeps them in), retract, stop and extend for all awnings,
and a card per awning. An awning that follows sun_exposure's *Clear-sky
extension* also gets sun_exposure's
[awning card](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/awnings.md#the-awning-card)
below its own: its preview, how far out it should be, and what each window
and area behind it needs.

![The Awnings page on a hot day after a shower. At the top the house card, then All awnings: 4 awnings, 2 out, 2 in, with Retract, Stop and Extend. Below, three awnings side by side, each with two cards. The upper card has the target and its row, the sun, a bar of today, the awning drawn in or out, the three buttons and the mode: the Kitchen Awning is in from row 8 "Awning not needed: in", the Living Room and the Terrace Awning are out from row 9 "Dry after rain". The lower card is sun_exposure's: Needed or Not needed, the awning from above and from the side with its shadow, until when it's needed, the clear-sky extension and how far out it is now, and a line for each window and area it shades.](dashboard-awnings.png)

### Decisions

Why each blind has its target:

![The Decisions page of the Office: "Office: why Hold (send nothing)?", with buttons for the controller's rules, the blind's rules and Re-send. A table of the 16 rule rows with their state: row 5, Manual override, active and marked; the rows below it not checked. Under the table the reason, the last command, the slats and the sensors the blind looks at. Below, today as lanes: the target, sunshine, the clear-sky sun with the forecast hatched, and the position with marks for the moves by hand.](dashboard-decisions.png)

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
protection, and the entities your rules look at, such as presence or a
holiday helper, with the rows using them; the sun sensors of the blinds
and awnings come last, under their own heading.
Tap a blind's name on the other pages to see only that blind.

![The top of the Decisions page on a sunny day in the hot season, with nobody home. The house card, with the hot season on. "Sensors for seasons and protection": the shading season on, the hot season on at a 24 h mean of 20.3 °C, wind and rain protection off. "What the rules look at": a tile for every entity in the rules, first the window contacts, gusts, rain, someone home, strong wind, the outdoor temperature and the sun, marked where a row using them is active for a blind, such as someone home with "Nobody home: awnings in" in bold. Below, under "Sun on each window and awning", the Sunshine sensor of each window and awning, with light on the east and south sides, all marked with "Heat: close fully" and "Sun: shade" in bold.](dashboard-decisions-top.png)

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
- `inputs`: the entities shown as what the rules look at, on the
  Decisions page. `hide` leaves some out; `add` shows more, such as the
  people behind a `zone.home` your rules look at.
- `sun`: passed on to sun_exposure's pages, with
  [the options of its dashboard](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/dashboard.md).

The blinds are in the order the sun goes round the house when they have a
sun_exposure window, else by name. Windows placed on a facade (for
[awnings](awnings.md)) are in their order along it, as on sun_exposure's
pages, and so are the awnings that follow sun_exposure's *Clear-sky
extension*, by where they hang.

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
use it, marked while one of those rows decides for a blind. The blinds'
sun sensors come last, under their own heading.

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
protection, with the seasons' thresholds and whether they are set by hand.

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
