# The rule list

Each blind's target comes from an **ordered list of rows**. The rows are
checked from top to bottom: the first row whose condition is true sets the
target.

A row reads like a sentence:

**When** ‹condition› **→** ‹target› (wait ‹x› before, keep ‹y› after)

The list is set on the controller and applies to every blind. A blind can
[differ](#per-blind-differences).

## Conditions

A row's condition combines (all must be true):

- **Blind conditions**, checked for each blind on its own sensors, so one
  row works for every blind:

  | Blind conditions | |
  |---|---|
  | *Sun sensor on / off* | the blind's sun sensor |
  | *In / outside shading season* | [shading season](wind-and-season.md#shading-season) |
  | *In / outside hot season* | [hot season](wind-and-season.md#hot-season) |
  | *Wind protection on / off* | |
  | *Rain protection on / off (for this blind)* | only for blinds set to [Protect from rain](wind-and-season.md#rain-protection) |
  | *Window open / closed* | the blind's [window sensors](#window-and-occupancy) |
  | *Occupied / Not occupied* | [presence](#window-and-occupancy) |
  | *Master switch on / off* | |
  | *Cover fully open / not fully open* | |
  | *Override active* | a [manual override](manual-override.md) |
- **Mode is one of**: the blind's mode. None picked: any mode.
- **Conditions**: Home Assistant's own, as in automations: state, numeric
  state, time, sun, zone, template, and/or/not.

If the sun sensor, a window sensor or the cover is unknown, the blind
holds. Unknown presence counts as someone home.

## Targets

| Target | Blind | Awning |
|---|---|---|
| `open` | open | retract |
| `closed` | close | retract |
| `shade` | the [shade action](shade-actions.md) | the shade action |
| `protected` | open | retract |
| `hold` | send nothing | send nothing |
| `simulation` | see below | see below |

**Simulation** is the one target that doesn't win. The rows below it
decide as usual, but nothing they ask for is sent: the target sensor
shows it with `_simulation` added (`closed_simulation`). Rows above it
still act. The default list uses it for the master switch; with your own
condition it can try out the rules on one blind before letting it move.
Moves by hand count during a simulation. When it ends, overrides end and
every target is sent.

A `shade` row can have its own shade action, e.g. "after 15:00 → shade
with tilt 40 %". That's how *Heat: close fully* closes blinds fully.

## Timing

A row can wait before it applies, and keep applying after its condition
ends. Both are optional.

**Wait before (minutes):** the condition must be true this long before the
row applies. Example: "sun on the window, wait 5 min" ignores a few
minutes of sun between clouds.

**Wait only while:** the wait is used only while these conditions are
true. Example: wait only while the sky is clear; on a cloudy day the row
doesn't wait.

**Keep after (minutes):** the row keeps applying this long after its
condition has become false. Example: "sun gone, keep 15 min" doesn't open
the blind for every cloud.

**Keep only while:** the keep is used only while these conditions are
true. Example: keep only while the sun is up; at sunset the blind opens at
once.

**Keep until raised by hand:** the row keeps applying until someone
raises the blind. See [below](#keep-until-raised-by-hand).

Setting a mode, a re-send and a restart skip waits and keeps. A row kept
until raised by hand survives a re-send and a restart.

### Keep until raised by hand

With this option, a row keeps applying after its condition ends, until
someone raises the blind by hand.

Close the blinds in the evening as you like. In the morning, each one
stays down until someone raises it; then the rules take over, and it
shades if the sun shines in. A blind left open follows the rules all
along. The recipe *Down at dawn: keep until raised* does this: "at
night, someone home, a blind, not fully open → hold, keep until raised by
hand". Awnings are left out (*Is a blind*): one that is in isn't fully
open either, and would stay in all morning.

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

Moving the blind down or tilting only the slats doesn't end it.

![The Decisions page of the Office at 08:05, after dawn: "Office: why Hold (send nothing)?". In the table of 13 rule rows, rows 1 to 9 are inactive. Row 10, "Down at dawn: keep until raised", is marked, with the condition "Occupied and Cover not fully open and Sun (elevation) below -6, until raised by hand", the target Hold and the state "leaving until raised by hand". The rows below it are not checked. Under the table: the reason "hold (Down at dawn: keep until raised): no command", the last command "closed" at 17:14 the evening before, the sun sensor "No light" and someone home.](rules-keep-until-raised.png)

*The Office in the morning: the sun is above −6°, so the condition of
row 10 is no longer true, but the row keeps holding the blind down until
someone raises it.*

When someone raises the blind, the rules decide as soon as it has stood
still for 5 seconds, and the new target is sent. No manual override
starts.

This needs shade_control to notice hand moves: it doesn't work with
*Manual moves: Ignore them*.

## The default list

Works with no edits. Every row can be changed, moved or deleted.

| # | When | → |
|---|---|---|
| 1 | Wind protection on | protected |
| 2 | Rain protection on (for this blind) | protected |
| 3 | Master switch off | simulation |
| 4 | Override active | hold |
| 5 | Mode is one of: manual | hold |
| 6 | Mode is one of: open, closed, shade | that mode |
| 7 | Drying after rain (awnings only) | shade, fully out |
| … | *your rows* | |
| 8 | **Heat: close fully**: sun sensor on and in hot season | shade, fully closed (awnings fully out) |
| 9 | **Nobody home: awnings in**: an awning, not occupied | open (in) |
| 10 | **Sun: shade**: sun sensor on and in shading season | shade |
| 11 | always | open |

- Wind and rain protection act even with the master switch off: they
  are above it.
- Modes set by hand are above your rows, so a mode chosen on the
  dashboard isn't overruled by a night or calendar row.
- Rows 7 and 9 are for awnings ([dry after rain](awnings.md#dry-after-rain),
  [the awning's modes](awnings.md#auto-the-rows-for-awnings)); a blind
  never matches them.
- The heat and sun rows use the blind's **shade delay** and **open delay**
  (default 0 and 15 min), set on the controller or per blind.

## Window and occupancy

**Window sensors** (per blind, optional): any on = window open.

**Occupancy sensors**: on the controller for the whole home (someone is
home), or per blind for its room. None: always occupied.

When a blind is added, window and occupancy sensors in its area are
suggested. Motion sensors aren't: they go off too quickly. Use an
occupancy sensor with its own timeout, or give the row a *keep*.

## Recipes

**Configure > Rule list > Add a row from a recipe** opens the row in the
editor, prefilled. The entities in the recipes are examples: adapt them to
your home.

**Night and morning**

| Recipe | When | → |
|---|---|---|
| Night, nobody home, hot season | from dusk until 07:30 (or dawn, if later), nobody home, in hot season | lowered, slats open |
| Night, nobody home | from dusk until 07:30 (or dawn, if later), nobody home | closed |
| Night, someone home | from dusk until 07:30 (or dawn, if later), someone home | hold |
| Down at dawn: keep until raised | at night, someone home, a blind (not an awning) not fully open | hold, [kept until raised by hand](#keep-until-raised-by-hand) |
| Bedroom at dawn: close until raised | at dawn before 07:30, someone home | closed, kept until raised by hand |
| Morning, workday | Workday sensor on and before `input_datetime.wake_up_workday` | closed |
| Morning, weekend or holiday | Workday sensor off and before `input_datetime.wake_up_weekend` | closed |

The three *Night* recipes and *Down at dawn* work together on the
controller's list: add them in the order of the table. At night the
night rows decide. A blind that is down at dawn stays down until someone
raises it; then it shades if the sun shines in. Blinds left open follow
the rules from 07:30.

![The Decisions page of the Living Room on a hot night: "Living Room: why Shade?". In the table of 13 rule rows, rows 1 to 6 are inactive. Row 7, "Night, nobody home, hot season", is active and marked, with the condition "Not occupied and In hot season and (Sun (elevation) below -6 or before 07:30)" and the target "Shade (lift 0 %, tilt 100 %; awnings: position 0 %)". The rows below it, among them row 8 "Night, nobody home", are not checked. Under the table: the last command at 17:14, the sun sensor "No light" and someone home "Clear".](rules-night-nobody-home.png)

*A hot night with nobody home: row 7 lowers the blind and leaves the slats
open. It stands above row 8, which would close them too.*

**Heat**

| Recipe | When | → |
|---|---|---|
| Early morning, hot season | 05:30–09:00 and in hot season | closed |
| Heat, someone home | sun sensor on, in hot season and someone home | shade (not fully closed) |
| Night cooling | in hot season, at night, window open | open |

**Windows, screens and calendars**

| Recipe | When | → |
|---|---|---|
| Door lockout | window open | hold |
| Glare | TV on and sun sensor on | shade |
| Calendar event running | `calendar.blinds` has an event called "Shade" | shade |

Recipes for only some blinds belong in those blinds' own rows: *Bedroom
at dawn* on each bedroom blind, *Glare* on the blinds in front of the
screen.

### Day of the week

Three ways:

1. A time condition with weekdays:
   ```yaml
   condition: time
   before: "07:00"
   weekday: [mon, tue, wed, thu, fri]
   ```
2. The **Workday** integration (`binary_sensor.workday_sensor`): also knows
   public holidays.
   ```yaml
   condition: and
   conditions:
     - condition: state
       entity_id: binary_sensor.workday_sensor
       state: "on"
     - condition: time
       before: "07:00"
   ```
3. Times from the dashboard: `before: input_datetime.wake_up_workday`.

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

A calendar entity shows only one event at a time: use a separate calendar
per group of blinds if events overlap.

## Configuring the list

Everything is in forms; YAML is only an option. Under **Settings >
Devices & services > Shade Control**, the ⚙ of *Shade control* opens the
controller's menu, and **Rule list** this one:

<p align="center"><img src="ui-rule-list.png" width="420" alt="The Rule list menu: &quot;Read top to bottom: the first active row sets each blind's target.&quot; Below it: Add a row, Add a row from a recipe, Edit a row, Move a row, Delete a row, Edit the list as YAML, Reset to the defaults, Back."></p>

<p align="center"><em>The Rule list menu, under the controller's ⚙.</em></p>

Changes are kept when you choose **Save and close** in the controller's
menu; close the dialog to drop them.

### Which row applies now

Every form of the rule list starts with the list as it is, and the
target each blind would get from it with the sensors as they are now. So
you see at once what a change does.

<p align="center"><img src="ui-edit-a-row.png" width="420" alt="The Edit a row form. The 13 rows, numbered, each with its target, such as &quot;10. Down at dawn: keep until raised → Hold&quot;. Below: &quot;With the sensors and entities as they are now, your blinds get these targets&quot;, one line per blind, here every blind on rule 7 (Night, nobody home, hot season) → Shade. At the bottom the row to edit, and Submit."></p>

<p align="center"><em>Every rule-list form starts like this: the rows, and what each blind gets from them right now.</em></p>

### A row in the editor

A row is one form, in the order you read it: its name, *when* it
applies, *then* what the blind gets, and how long it waits and keeps.

<p align="center"><img src="ui-row-form.png" width="380" alt="The form of the row &quot;Down at dawn: keep until raised&quot;. When the row applies (all of these): the blind conditions Occupied and Cover not fully open; Mode is one of: empty; the condition &quot;Elevation is below -6&quot; for the Sun. Then: target Hold (send nothing). Own shade action, folded. Wait and keep: Use the blind's delays off, Wait before empty, Keep after empty, Keep only while &quot;Someone home is detected&quot; and &quot;the time is before 12:00&quot;, Keep until raised by hand on."></p>

<p align="center"><em>One row in the editor: "Down at dawn: keep until raised".</em></p>

| In the form | What it does | In YAML |
|---|---|---|
| Name | what the dashboard and the trace call the row | `name` |
| Blind conditions | facts checked on each blind's own sensors ([Conditions](#conditions)) | `blind_conditions` |
| Mode is one of | the blind's mode; empty: any | `modes` |
| Conditions | Home Assistant's own conditions, as in automations | `conditions` |
| Target | what the blind gets ([Targets](#targets)) | `target` |
| Own shade action | how this row shades, if not as the blind does | `shade_action` |
| Use the blind's delays | wait and keep the blind's shade and open delays | `blind_delays` |
| Wait before, Wait only while | [Timing](#timing) | `wait`, `wait_while` |
| Keep after, Keep only while | [Timing](#timing) | `keep`, `keep_while` |
| Keep until raised by hand | [Keep until raised by hand](#keep-until-raised-by-hand) | `keep_until_raised` |

All parts of *When the row applies* must be true together. *Add a row*
puts a new row above the heat row; *Move a row* puts it anywhere.

### As YAML

The examples in these docs show whole lists as YAML, because that's
short to read. You can enter them either way: add each row in the form
above, or paste the list into **Edit the list as YAML**.

**Edit the list as YAML** takes the same rows as a list:

```yaml
- id: wind
  name: Wind protection
  blind_conditions: [wind]
  target: protected
- id: glare
  name: Glare
  blind_conditions: [sun]
  conditions:
    - condition: state
      entity_id: media_player.tv
      state: "on"
  target: shade
  shade_action: {shade_action: tilt, shade_position: 0, shade_tilt: 40}
```

Fields: `id`, `name`, `blind_conditions` (`sun`, `not_sun`, `season`,
`not_season`, `hot`, `not_hot`, `wind`, `not_wind`, `rain`, `not_rain`,
`window_open`, `window_closed`, `occupied`, `not_occupied`, `override`,
`master_on`, `master_off`, `cover_open`, `cover_not_open`), `modes`,
`conditions`, `target` (`open`, `closed`, `shade`, `protected`, `hold`,
`mode`, `simulation`), `wait`, `wait_while`, `keep`, `keep_while`, `keep_until_raised`,
`blind_delays` (use the blind's delays), `shade_action`.

## Per-blind differences

A blind uses the controller's list, with its own differences. They are
on the last form of the blind's settings (its ⚙), **Rules of this
blind**, which shows the list as this blind gets it:

<p align="center"><img src="ui-blind-rules.png" width="420" alt="Rules of this blind, for the Bedroom: the controller's list with the blind's differences, 15 rows, among them &quot;7. Night cooling → Open (this blind only)&quot; and &quot;8. Bedroom at dawn: close until raised → Closed (this blind only)&quot;. Below: &quot;With the sensors and entities as they are now, this blind gets: rule 9 (Night, nobody home, hot season) → Shade&quot;. Then the menu: Save, Edit a row, Add a row for this blind only, Leave out rows / use them again, Delete a row of this blind, Edit the differences as YAML, Back to the shade action, Back to the basics."></p>

<p align="center"><em>The last form of a blind's settings: the list as this blind gets it.</em></p>

- **Edit a row**: the blind gets its own version of that row. Once it
  has one, **Use the controller's row again** removes it.
- **Add a row for this blind only**, marked *(this blind only)*.
- **Leave out rows** the blind doesn't need, and use them again.
- **Delete a row of this blind**, one it has added.
- **Edit the differences as YAML**.

**Save** keeps the changes. Everything else follows the controller's
list, also when it changes later.

## Why did my blind do that?

Look at the attributes of `sensor.<blind>_target`:

- `rule`: the row that set the target.
- `trace`: every row's state.
- `reason`: what happened to the command.
- `errors`: conditions that aren't valid.

Or try it out in [test mode](testing.md).
