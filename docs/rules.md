# The rule list

Each blind's target comes from an **ordered list of rules**, read top to
bottom: the first rule that is active sets the target. A row reads like a
sentence:

> **When** ‹condition› **→** ‹target› (wait ‹x› before, keep ‹y› after)

The list belongs to the controller and applies to every blind. A blind
stores only its differences (see [Per-blind differences](#per-blind-differences)).

## Conditions

A row's condition is its **blind conditions** and its **conditions**,
all ANDed:

- Blind conditions: *Shade sensor on / off*, *In / outside shading season*,
  *Wind protection on*, *Override active*, *Mode is manual*, *Mode is open,
  closed or shade*, *Master switch off*. Each is checked on the blind's own
  sensors and state (its shade sensor, its mode, its override, and so on),
  so one controller row works for every blind.
- Conditions: Home Assistant's own, from the automation editor: state,
  numeric state, time (with weekdays), sun, zone, template, and/or/not.

An unknown or unavailable entity makes a condition false, with one
exception: the shade sensor. While it's unknown, a row that needs it holds
its current state, and the rows below it don't apply (the blind isn't
commanded).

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

Works with zero edits:

| # | When | → | Timing |
|---|---|---|---|
| 1 | Wind protection on | protected | (the wind hold time) |
| 2 | Master switch off | hold | |
| 3 | Override active | hold | |
| 4 | Mode is manual | hold | |
| 5 | Mode is open / closed / shade | that mode | |
| … | *your rows* | | |
| 6 | Shade sensor on and in shading season | shade | wait: shade delay (only while the blind's shade-delay enable); keep: open delay (only while its open-delay enable) |
| 7 | always | open | |

- Wind protection is above the master switch, so it acts even with
  automation off.
- Modes set by hand (rows 4–5) are above your rows, so a mode chosen on the
  dashboard isn't overruled by an evening or calendar row.
- New rows go just above the sun row unless you choose another place.
- Built-in rows can be moved and (except wind protection) deleted, but their
  conditions are fixed. Their names can be changed.
- *Ignore shading season* on a blind is its sun row without the season condition.
- The sun row's delays come from the controller (default: shade 0 min, open
  15 min), [overridable per blind](shade-actions.md#controller-defaults). Its "only while" sensors are the blind's
  *Shade delay only while …* and *Open delay only while …* (unknown counts
  as on; none: always).

## Recipes

**Configure > Rule list > Add a row from a recipe** opens the row in the
editor, prefilled, named in your language. Adapt the entities to your
house: the ones in the recipes are examples.

| Recipe | When | → |
|---|---|---|
| Evening, nobody home | sun below −6° and `input_boolean.nobody_home` on | closed |
| Evening, someone home | sun below −6° and `nobody_home` off | hold |
| Morning, workday | Workday sensor on and before `input_datetime.wake_up_workday` | closed |
| Morning, weekend or holiday | Workday sensor off and before `input_datetime.wake_up_weekend` | closed |
| Hot morning | 05:30–09:00 and in shading season | closed |
| Calendar event running | `calendar.blinds` on and its event is called "Shade" | shade |
| Away and hot | nobody home and shade sensor on | closed |
| Door lockout | terrace door open | hold (just below wind protection) |
| Glare | TV on and shade sensor on | shade |
| Tilt by time | after 15:00 and shade sensor on | shade with tilt 40 % |

Use sun below −15° instead of −6° for later evenings. Recipes for only some
blinds (bedroom mornings, the terrace door) belong in those blinds' extra
rows.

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
or down, delete, or edit the whole list as YAML. The forms show the list and,
with the current states, which row wins for each blind. That already counts
changes you haven't saved yet (then without the waits: it shows where each
blind is heading). Changes are kept until **Save and close** in the main
menu.

The YAML form takes a list of rows:

```yaml
- id: wind
  builtin: wind
- id: eve1
  name: Evening, nobody home
  conditions:
    - condition: numeric_state
      entity_id: sun.sun
      attribute: elevation
      below: -15
    - condition: state
      entity_id: input_boolean.nobody_home
      state: "on"
  target: closed
- id: glare
  name: Glare
  blind_conditions: [shade]
  conditions:
    - condition: state
      entity_id: media_player.tv
      state: "on"
  target: shade
  wait: 0
  shade_action: {shade_action: tilt, shade_position: 0, shade_tilt: 40}
```

Fields: `id`, `name`, `builtin` (built-in rows only), `blind_conditions` (`shade`,
`not_shade`, `season`, `not_season`, `wind`, `override`, `mode_manual`,
`mode_set`, `master_off`), `conditions`, `target`, `wait`, `wait_while`,
`keep`, `keep_while` (minutes and conditions), `shade_action`. Rows without
an id get one. Wind protection is always kept.

## Per-blind differences

In a blind's settings, under *Rule differences*:

- **Rows to leave out**: rows of the controller's list this blind doesn't use.
- **Extra rows** (YAML, same format): rows only for this blind. `after:
  <rule id>` sets where each goes (`after: ""` = at the top); without it, just
  above the sun row.
- **Changed rows** (YAML): `<rule id>: {fields}` for rows that differ on
  this blind (e.g. a later wake-up time). Built-in rows: only the name.

Differences refer to rule ids, so they survive reordering the controller's
list.

## Why did my blind do that?

The target sensor's attributes:

- `rule`: the winning row ("6. Sun").
- `trace`: every row's state ("active", "entering until 14:05",
  "leaving until 14:20", "inactive").
- `reason`: what happened to the command ("sent", "unchanged",
  "hold (Manual override): no command", "master switch off: no command",
  "cover unavailable: sent when it's back").
- `pending_until`, `last_command`, `last_command_at`; for "block the sun"
  also `profile_angle`, `cutoff_angle`, `tilt_target`.
- `errors`: conditions that aren't valid (such rows never match).
