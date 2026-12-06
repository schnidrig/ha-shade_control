# The rule list

Each blind's target comes from an **ordered list of rules**, read top to
bottom: the first rule that is active sets the target. A row reads like a
sentence:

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
  | The blind's manual override | *Override active* | `override` |

  The override has only one form: rows below the override row only win
  when there is none. A row with both forms of a fact would never apply,
  so the forms refuse it.
- **Mode is one of**: the blind's mode is one of those picked (*Manual*,
  *Open*, *Closed*, *Shade*, *Auto*). None picked: any mode.
- Conditions: Home Assistant's own, from the automation editor: state,
  numeric state, time (with weekdays), sun, zone, template, and/or/not.

An unknown or unavailable entity makes a condition false, with two
exceptions: the sun sensor and the window. While the sun sensor is
unknown, *Sun sensor on* and *Sun sensor off* are both unknown, not false:
a row that needs one of them holds its current state, and the rows below it
don't apply (the blind isn't commanded). If another part of the row is
false, the row is simply false. The window works the same way: while none
of its sensors is on and one is unknown, *Window open* and *Window closed*
are both unknown. That's safe either way: a lockout row that was active
stays active, and night cooling doesn't open a blind on a guess. An
unknown occupancy sensor counts as occupied (the cautious side: nobody is
shut in the dark). Season, hot season, wind and rain are never unknown:
their sensors keep the last state.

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

A row may have its own shade action (e.g. "after 15:00 → shade with tilt
40 %"). Flexibility comes from conditions, not from more targets.
A row's own shade action lifts and tilts as it says: a lift or tilt that
follows the open limit or blocks the sun only if the row sets it, never
because the blind's own shade action does. So *Heat: close fully* closes
a blind that otherwise follows the open limit.

## Timing

- **Wait before:** the condition must hold this long before the row
  applies. *Wait only while*: the wait applies only while these conditions
  hold; when they stop holding during the wait, the row applies at once.
- **Keep after:** the row keeps applying this long after its condition
  ends. *Keep only while*: likewise; when they stop holding, the row ends at
  once.

A pending wait or keep is cancelled when the condition flips back. Setting
a mode, a re-send and a restart evaluate the list **without** waits: rows
whose condition holds apply at once.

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
- In heat, the heat row wins over the sun row: blinds close fully, slats
  too, wherever the sun shines in. Its own shade action is an ordinary
  row field: change it, or delete the row to shade as usual in heat. The
  rule list shows a row's own shade action after its target, e.g.
  *Shade (own action: lift 0 %, tilt 0 %; awnings: Fully out)*.
- New rows go just above the heat row unless you choose another place.
- Delete wind or rain protection or move it below the master switch and it
  no longer protects in every situation: the list does what it says.
- The rain row came with this release. A list you have edited never gets
  rows added: add it yourself (blind condition *Rain protection on*, target
  *protected*, just below wind protection), or reset the list to the
  defaults.
- An empty list stays empty: no blind is commanded. The default list is
  only used until the list is first edited.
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
- Target *the mode*: the blind's mode when it's open, closed or shade (used
  by row 6).

## Window and occupancy

A blind can have **window sensors** (on its basics form, optional, one or
more binary sensors): the window or door behind the blind; a blind in front
of a door and a window gets both. Any on = open. None: the window counts as
closed. Unknown: see [Conditions](#conditions).

**Occupancy sensors** are set on the controller (**Configure > Settings**,
e.g. a binary sensor that is on while someone is home), and a blind can
have its own instead (on its basics form, e.g. its room's occupancy
sensor). A blind with its own uses only those; the others use the
controller's. Any on = occupied. None at all: always occupied, so rows
behave as without them. Unknown counts as occupied. Presence at home and
in a room are the same fact here: *Evening, nobody home* closes every
blind when the house is empty, and a blind with a room sensor closes when
its room is.

With them, one controller row covers every blind, each with its own
window or room, instead of one row per blind with that window's contact in
a condition. When a blind is added, binary sensors with device class
`window`, `door` or `opening` in the cover's area (or on its device) are
suggested as window sensors, and those with device class `occupancy` or
`presence` in its area as occupancy sensors. Motion sensors aren't
suggested: they go off seconds after the last movement, and shade_control
adds no delay of its own. Use an occupancy or presence sensor with its own
timeout, or give the row a *keep* (e.g. keep 15 min).

## Recipes

**Configure > Rule list > Add a row from a recipe** opens the row in the
editor, prefilled, named in your language. Adapt the entities to your
house: the ones in the recipes are examples. The presence recipes use the
[occupancy sensors](#window-and-occupancy); without any, they count
everyone as home.

| Recipe | When | → |
|---|---|---|
| Evening, nobody home | sun below −6° and not occupied | closed |
| Evening, someone home | sun below −6° and occupied | hold |
| Morning, workday | Workday sensor on and before `input_datetime.wake_up_workday` | closed |
| Morning, weekend or holiday | Workday sensor off and before `input_datetime.wake_up_weekend` | closed |
| Early morning, hot season | 05:30–09:00 and in hot season | closed |
| Calendar event running | `calendar.blinds` on and its event is called "Shade" | shade |
| Heat, someone home | sun sensor on, in hot season and occupied | shade (the blind's own shade action, not fully closed) |
| Door lockout | window open | hold (just below the protection rows) |
| Night cooling | in hot season, sun below the horizon, sun sensor off and window open | open |
| Glare | TV on and sun sensor on | shade (the blind's delays; just below the heat row) |

Recipes for only some blinds (bedroom mornings, glare) belong in those
blinds' extra rows: add the row there, or add it here and leave it out in
the other blinds.

- **Evening** rows apply from dusk until dawn, while the sun is below −6°.
  At dawn they end, and the rows below them decide: without a morning row,
  that's *Otherwise open*, so blinds open at dawn (around 05:00 in June).
  A blind closed by hand in the evening opens then too: its manual
  override ends because the target changes. Add the morning rows with the
  evening rows, above them, so blinds stay closed until the wake-up time.
  From midnight, the morning rows also close blinds that are still open.
  Sun below −15° instead of −6° closes later in the evening, but also
  ends earlier in the morning.
- **Early morning, hot season** keeps rooms dark in summer, when the sun rises
  long before people get up. The hot season stands for summer here; use a
  date or a sun condition instead if you like.

- **Door lockout** keeps a blind from moving while its door or window is
  open. *Hold* sends nothing, so a blind already moving when the door
  opens keeps going; the blind controller's own safety applies. The row
  is below wind and rain protection, so a blind in front of an open door
  still retracts in wind or rain; it's above the master switch only if you
  move it there.
- **Night cooling** opens blinds in front of open windows on hot nights.
  For "only while it's cooler outside than inside", add a template
  condition with your own temperatures: shade_control has no temperature
  inputs. Put it above the evening and morning rows, or they win at night
  and it never applies.
- **Door lockout and Night cooling** both use *Window open*, and the
  lockout is near the top, so it always wins: with both on the controller,
  night cooling never applies. Give the lockout only to blinds in front of
  doors (as their extra row, or leave it out in the others), and night
  cooling to blinds in front of windows.
- **Heat, someone home** keeps the blind's own shade action in occupied
  rooms in heat; with the default *Heat: close fully* row below it, empty
  rooms still close fully.
- **Glare** uses a TV as the example; *Occupied* works too. It goes just
  below the heat row, so in heat the blind still closes fully, and it
  waits the blind's delays, so passing clouds don't move it. Its use is
  outside shading season, when the low winter sun dazzles: in shading
  season the sun row shades anyway.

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
rows of the installed release (after a confirmation). The forms show the
list and, with the sensors and entities as they are now, which row wins and which
target each blind gets. That already counts changes you haven't saved yet
(then without the waits: it shows where each blind is heading). Changes are
kept until **Save and close** in the main menu.

Home Assistant's dialogs have no back button. Instead, every dialog that
picks a row has a **← Back** choice, and the row and YAML forms have **Go
back without changes**: tick it and submit to return to the menu.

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
`master_on`, `master_off`), `modes` (`manual`, `open`, `closed`, `shade`,
`auto`; empty: any), `conditions`, `target` (`open`, `closed`, `shade`, `protected`, `hold`,
`mode`), `wait`, `wait_while`, `keep`, `keep_while` (minutes and
conditions), `blind_delays` (true: wait and keep are the blind's delays),
`shade_action`. Rows without an id get one. The list is stored as written.
The blind conditions `mode_manual` and `mode_set` of earlier releases are
still read, as `modes: [manual]` and `modes: [open, closed, shade]`.

## Per-blind differences

A blind uses the controller's list with its own differences. They're the
last step of a blind's settings, **Rules of this blind**: the blind's list,
which row wins for it right now, and a menu:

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

- `rule`: the winning row ("8. Sun").
- `trace`: every row's state ("active", "entering until 14:05",
  "leaving until 14:20", "inactive").
- `reason`: what happened to the command ("sent", "unchanged",
  "hold (Manual override): no command", "master switch off: no command",
  "cover unavailable: sent when it's back").
- `pending_until`, `last_command`, `last_command_at`; for "block the sun"
  also `profile_angle`, `cutoff_angle`, `tilt_target`.
- `errors`: conditions that aren't valid (such rows never match).
