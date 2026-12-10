# The rule list

Each blind's target comes from an **ordered list of rules**. The rows are
checked from top to bottom: the first row whose condition is true sets the
target, and the rows below it are ignored. A row with a wait or keep time
counts from when its wait ends until its keep ends (see [Timing](#timing)).

A row reads like a sentence:

> **When** ‹condition› **→** ‹target› (wait ‹x› before, keep ‹y› after)

The list belongs to the controller and applies to every blind. A blind
stores only its differences (see [Per-blind differences](#per-blind-differences)).

## Conditions

A row's condition is its **blind conditions**, its **modes** and its
**conditions**, all ANDed:

- Blind conditions, each checked on the blind's own sensors and state, so
  one controller row works for every blind. Every fact has both forms:

  | Fact | Blind conditions | YAML |
  |---|---|---|
  | The blind's sun sensor | *Sun sensor on / off* | `sun`, `not_sun` |
  | [Shading season](wind-and-season.md#shading-season) | *In / outside shading season* | `season`, `not_season` |
  | [Hot season](wind-and-season.md#hot-season) | *In / outside hot season* | `hot`, `not_hot` |
  | Wind protection (the blind's) | *Wind protection on / off* | `wind`, `not_wind` |
  | [Rain protection](wind-and-season.md#rain-protection), if the blind is set to *Protect from rain* | *Rain protection on / off (for this blind)* | `rain`, `not_rain` |
  | The blind's [window sensors](#window-and-occupancy) | *Window open / closed* | `window_open`, `window_closed` |
  | [Occupancy sensors](#window-and-occupancy): the blind's, else the controller's | *Occupied / Not occupied* | `occupied`, `not_occupied` |
  | The master switch | *Master switch on / off* | `master_on`, `master_off` |
  | The cover's position: fully open is 100 %, or the state `open` for a cover without a position; moving isn't | *Cover fully open / not fully open* | `cover_open`, `cover_not_open` |
  | The blind's manual override | *Override active* | `override` |
- **Mode is one of**: the blind's mode is one of those picked (*Manual*,
  *Open*, *Closed*, *Shade*, *Auto*). None picked: any mode.
- Conditions: Home Assistant's own, from the automation editor: state,
  numeric state, time (with weekdays), sun, zone, template, and/or/not.

What an unknown or unavailable input counts as:

| Input | Unknown counts as |
|---|---|
| Sun sensor | hold |
| The cover (*Cover fully open / not fully open*) | hold |
| Window sensors (none on, one unknown) | hold |
| Occupancy sensors | occupied |
| Shading season, hot season, wind, rain | the last known value |
| *Only while …* sensors (delays, position limits) | on |
| Entities in Home Assistant conditions | false |

Hold: as *the last known value*. But if a row was false only because of
that sensor, the rules stop at this row until the sensor is known again or
another part of the row's condition becomes false.

Rows are evaluated again whenever an entity they use changes, and once a
minute (for time, sun and template conditions).

## Targets

| Target | Blind | Awning |
|---|---|---|
| `open` | open | retract |
| `closed` | close | retract |
| `shade` | the shade action (favourite, position or tilt) | the shade action (out, favourite or position) |
| `protected` | open | retract |
| `hold` | send nothing | send nothing |

A `shade` row normally uses the blind's shade action, as it is: if the
blind's lift follows the open limit or its tilt blocks the sun, so does the
row.

A row may instead have its own shade action (e.g. "after 15:00 → shade
with tilt 40 %"). It replaces the blind's completely: nothing is taken from
the blind's. That's why *Heat: close fully* closes a blind fully, even one
whose shade action follows the open limit.

Flexibility comes from conditions, not from more targets.

## Timing

A row can wait before it applies, and keep applying after its condition
ends. Both are optional.

**Wait before (minutes):** the condition must be true this long before the
row applies. Example: "sun on the window, wait 5 min" ignores a few
minutes of sun between clouds.

**Wait only while:** the wait is used only while these conditions are
true. If one becomes false during the wait, the row applies at once.
Example: wait only while the sky is clear; on a cloudy day the row
doesn't wait.

**Keep after (minutes):** the row keeps applying this long after its
condition has become false. Example: "sun gone, keep 15 min" doesn't open
the blind for every cloud.

**Keep only while:** the keep is used only while these conditions are
true. If one becomes false, the row ends at once. Example: keep only
while the sun is up; at sunset the blind opens at once.

**Keep until raised by hand:** the row keeps applying until someone
raises the blind. See [below](#keep-until-raised-by-hand).

If the condition changes back during a wait or a keep, the wait or keep
is cancelled.

Setting a mode, a re-send and a restart don't wait: each row applies if
its condition is true right now, and not otherwise. A row kept until
raised by hand stays.

### Keep until raised by hand

With this option, a row keeps applying after its condition ends, until
someone raises the blind by hand.

Example: "someone home, blind not fully open, at night → hold, keep until
raised by hand". Whatever is down at dawn stays down until someone raises
it.

The row ends when:

- someone raises the blind by hand, by at least the
  [minimum position change](manual-override.md#minimum-move);
- the blind is fully open;
- the time in *Keep after (minutes)* is up, counted from when the
  condition ended. Leave it empty for no limit; with e.g. 300, the row
  ends after 5 hours at the latest, even if nobody raised the blind;
- a condition in *Keep only while* is no longer true. Leave it empty if
  you don't need it. With e.g. "someone is home", the row ends when
  everyone has left;
- a mode is set.

These don't end it:

- moving the blind down;
- tilting only the slats;
- moving it while the row's condition still holds.

When someone raises the blind, the rules decide at once and the new
target is sent. No manual override starts. So you can raise every blind
in the morning, and each one shades if the sun shines in.

The row keeps going through a restart, a re-send, the master switch, and
wind and rain protection.

This needs shade_control to notice hand moves. If the blind's
[manual moves](manual-override.md) setting is *Ignore them*, it doesn't:
raising the blind then doesn't end the row. It ends only when the blind is
fully open, the time is up, a *Keep only while* condition is no longer
true, or a mode is set.

### State machine

One machine per row; the target is the highest row that is Active or
Leaving.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Inactive
    Inactive --> Entering: condition true
    Entering --> Inactive: condition false
    Entering --> Active: wait elapsed, or no wait
    Active --> Leaving: condition false
    Leaving --> Active: condition true again
    Leaving --> Inactive: keep elapsed, or no keep
```

## The default list

Works with zero edits. Its rows are ordinary rows: every field can be
changed, and any row can be moved or deleted, wind protection included.

| # | When | → | Timing |
|---|---|---|---|
| 1 | Wind protection on | protected | (the wind hold time) |
| 2 | Rain protection on (for this blind) | protected | (the rain hold time) |
| 3 | Master switch off | hold | |
| 4 | Override active | hold | |
| 5 | Mode is one of: manual | hold | |
| 6 | Mode is one of: open, closed, shade | that mode | |
| … | *your rows* | | |
| 7 | **Heat: close fully**: sun sensor on and in hot season | shade, with its own shade action: lift 0 %, tilt 0 %; awnings fully out | the blind's delays |
| 8 | **Sun: shade**: sun sensor on and in shading season | shade, with the blind's shade action | the blind's delays: wait = shade delay (only while the blind's shade-delay enable), keep = open delay (only while its open-delay enable) |
| 9 | always | open | |

- Wind and rain protection are above the master switch, so they act even
  with automation off: wind and wet fabric are damage, not comfort. Rain
  protection only acts on blinds set to *Protect from rain* (awnings by
  default).
- Modes set by hand (rows 5–6) are above your rows, so a mode chosen on the
  dashboard isn't overruled by an evening or calendar row.
- In heat, the heat row applies, not the sun row below it: blinds close fully, slats
  too, wherever the sun shines in. Its own shade action is an ordinary
  row field: change it, or delete the row to shade as usual in heat. The
  rule list shows a row's own shade action after its target, e.g.
  *Shade (own action: lift 0 %, tilt 0 %; awnings: Fully out)*.
- **The blind's delays** (a row option, on in the heat and sun rows): the
  row waits the blind's shade delay and keeps for its open delay, instead
  of its own wait and keep. The delays come from the controller (default: shade 0 min,
  open 15 min), [overridable per blind](shade-actions.md#controller-defaults).
  Their "only while" sensors are the blind's *Shade delay only while …* and
  *Open delay only while …* (unknown counts as on; none: always).
- *Ignore shading season* on a blind: for that blind, rows don't need *In
  shading season*: it counts as met, so the blind shades all year. *Outside
  shading season* is still the real season, so winter rows still work for
  it, and the hot season isn't affected.

## Window and occupancy

A blind can have **window sensors** (optional, one or
more). Any on = open. None: the window counts as
closed. Unknown: see [Conditions](#conditions).

**Occupancy sensors** are set on the controller. A blind can
have its own instead. A blind with its own uses only those. Any on = occupied. None at all: always occupied. Unknown counts as occupied. 

When a blind is added, binary sensors with device class
`window`, `door` or `opening` in the cover's area (or on its device) are
suggested as window sensors, and those with device class `occupancy` or
`presence` in its area as occupancy sensors. Motion sensors aren't
suggested: they go off seconds after the last movement, and shade_control
adds no delay of its own. Use an occupancy or presence sensor with its own
timeout, or give the row a *keep* (e.g. keep 15 min).

## Recipes

**Configure > Rule list > Add a row from a recipe** opens the row in the
editor, prefilled. Adapt the entities to your
house: the ones in the recipes are examples. The presence recipes use the
[occupancy sensors](#window-and-occupancy); without any, they count
everyone as home.

| Recipe | When | → |
|---|---|---|
| Night, nobody home, hot season | from dusk until 07:30 (or dawn, if later), not occupied, in hot season | shade with its own action: lowered, slats open (lift 0 %, tilt 100 %; awnings retracted). At the top, below the mode rows |
| Night, nobody home | from dusk until 07:30 (or dawn, if later) and not occupied | closed |
| Night, someone home | from dusk until 07:30 (or dawn, if later) and occupied | hold |
| Down at dawn: keep until raised | sun below −6°, occupied and the blind not fully open | hold, [kept until raised by hand](#keep-until-raised-by-hand), only while someone is in `zone.home` and before 12:00 |
| Bedroom at dawn: close until raised | the first minutes after dawn (sun −6° to −4°), before 07:30, occupied | closed, kept until raised by hand, as above. At the top, below the mode rows |
| Morning, workday | Workday sensor on and before `input_datetime.wake_up_workday` | closed |
| Morning, weekend or holiday | Workday sensor off and before `input_datetime.wake_up_weekend` | closed |
| Early morning, hot season | 05:30–09:00 and in hot season | closed |
| Calendar event running | `calendar.blinds` on and its event is called "Shade" | shade |
| Heat, someone home | sun sensor on, in hot season and occupied | shade (the blind's own shade action, not fully closed) |
| Door lockout | window open | hold (just below the protection rows) |
| Night cooling | in hot season, sun below the horizon, sun sensor off and window open | open |
| Glare | TV on and sun sensor on | shade (the blind's delays; just below the heat row) |

The five night recipes work together. Add them in the order of the table:
the night rows decide while it's dark; at dawn, a blind that someone has
lowered stays as it is until they raise it, and then the rules decide at
once (it shades if the sun shines in). Blinds left fully open follow the
rules from 07:30. *Before 12:00* in the keep-until-raised rows is a
safety limit, in case a move up is never seen (a remote the cover doesn't
report).

Recipes for only some blinds (bedroom mornings, glare) belong in those
blinds' extra rows: add the row there, or add it here and leave it out in
the other blinds.

### Day of the week

Three ways, all standard conditions:

1. A time condition with weekdays:
   ```yaml
   condition: time
   after: "00:00"
   before: "07:00"
   weekday: [mon, tue, wed, thu, fri]
   ```
2. The **Workday** integration (`binary_sensor.workday_sensor`): off on
   weekends and on the public holidays of your country or canton, and you can
   add your own days off. Better than weekdays: Christmas counts as a weekend.
   ```yaml
   condition: and
   conditions:
     - condition: state
       entity_id: binary_sensor.workday_sensor
       state: "on"
     - condition: time
       before: "07:00"
   ```
3. Times from the dashboard: the time condition accepts `input_datetime`
   helpers (`before: input_datetime.wake_up_workday`), so wake-up times change
   without opening shade_control's settings.

"Not before sunrise": add `condition: sun` with `after: sunrise` (and an
offset) to the same `and`. One-off exceptions: a row above ("calendar event
'Sleep in' is running → closed"), or days off in the Workday sensor.

### Calendars

A calendar entity is `on` while an event runs, and its `message` attribute
is the event's title:

```yaml
- condition: state
  entity_id: calendar.blinds
  state: "on"
- condition: state
  entity_id: calendar.blinds
  attribute: message
  state: Shade
```

The calendar entity shows only **one** current event, so overlapping events
(e.g. "all: auto" and "bedrooms: closed") don't work. Use a separate
calendar per group.

## Configuring the list

**Configure > Rule list**: add a row (empty or from a recipe), edit, move up
or down, delete, edit the whole list as YAML, or reset it to the default
rows of the installed release. The forms show the
list and, with the sensors and entities as they are now, which row applies and which
target each blind gets. That already counts changes you haven't saved yet
(then without the waits: it shows where each blind is heading). Changes are
kept until **Save and close** in the main menu.

The YAML form takes a list of rows:

```yaml
- id: wind
  name: Wind protection
  blind_conditions: [wind]
  target: protected
- id: eve1
  name: Evening, nobody home
  blind_conditions: [not_occupied]
  conditions:
    - condition: numeric_state
      entity_id: sun.sun
      attribute: elevation
      below: -15
  target: closed
- id: glare
  name: Glare
  blind_conditions: [sun]
  conditions:
    - condition: state
      entity_id: media_player.tv
      state: "on"
  target: shade
  wait: 0
  shade_action: {shade_action: tilt, shade_position: 0, shade_tilt: 40}
```

Fields: `id`, `name`, `blind_conditions` (`sun`, `not_sun`, `season`,
`not_season`, `hot`, `not_hot`, `wind`, `not_wind`, `rain`, `not_rain`,
`window_open`, `window_closed`, `occupied`, `not_occupied`, `override`,
`master_on`, `master_off`, `cover_open`, `cover_not_open`), `modes` (`manual`, `open`, `closed`, `shade`,
`auto`; empty: any), `conditions`, `target` (`open`, `closed`, `shade`, `protected`, `hold`,
`mode`), `wait`, `wait_while`, `keep`, `keep_while` (minutes and
conditions), `blind_delays` (true: wait and keep are the blind's delays),
`keep_until_raised` (true: keep until raised by hand),
`shade_action`. Rows without an id get one. The list is stored as written.

## Per-blind differences

A blind uses the controller's list with its own differences. 

Menu:

- **Edit a row**: a row of the controller's list becomes this blind's **own
  version** (marked so in the list). Later changes to that row on the
  controller don't apply to this blind.
- **Use the controller's row again**: removes the own version; the
  controller's row applies again, with its later changes.
- **Add a row for this blind only** (marked *this blind only*), placed where
  you choose; **Edit a row** can place it elsewhere, **Delete a row of this
  blind** removes it.
- **Leave out rows / use them again**: rows of the controller's list this
  blind doesn't use.
- **Back to the shade action** and **Back to the basics**: change earlier
  steps; what you entered, rule differences included, is kept.
- **Edit the differences as YAML**:
  - *Rows to leave out*.
  - *Extra rows*: rows in the list format above. `after: <rule id>` sets
    where each goes (`after: ""` = at the top); without it, just above the
    heat row.
  - *Changed rows*: `<rule id>: {fields}`. Only the fields given are the
    blind's own; the others follow the controller's row. (An own version
    from the dialog has every field.)

Differences refer to a row's **id** (`wind`, `sun`, `default`, … for the
default rows, a random id like `b7885a57` for added ones), not its number.
The numbers in the forms are only labels. When the controller's list
changes:

| On the controller | The blind's differences |
|---|---|
| Rows moved | Stay with their rows. |
| A field of a row changed | The blind gets the new value, unless it has its own version of the row (or, in YAML, its own value for that field). |
| A row deleted | Leaving it out and changes to it no longer apply. |
| The row an extra row goes after deleted | The extra row goes to the default place (above the heat row, else the sun row, else *Otherwise open*, else at the end). |
| A row deleted and added again | It's a new row with a new id: the old differences don't apply. In the YAML form, keep the old `id` and they do. |

**Rules of this blind** lists differences that refer to rows the
controller's list no longer has. Saving the blind removes them.

## Why did my blind do that?

The target sensor's attributes:

- `rule`: the row that set the target ("8. Sun").
- `trace`: every row's state ("active", "entering until 14:05",
  "leaving until 14:20", "leaving until raised by hand", "inactive").
- `reason`: what happened to the command ("sent", "unchanged",
  "hold (Manual override): no command", "master switch off: no command",
  "cover unavailable: sent when it's back").
- `pending_until`, `last_command`, `last_command_at`; for "block the sun"
  also `profile_angle`, `cutoff_angle`, `tilt_target`.
- `errors`: conditions that aren't valid (such rows never match).
