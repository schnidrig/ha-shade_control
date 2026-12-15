# Shade Control

A Home Assistant integration that turns modes, sensors and conditions into
reliable commands for blinds and awnings.

```mermaid
flowchart LR
  S["<img src='https://raw.githubusercontent.com/schnidrig/ha-sun_exposure/main/custom_components/sun_exposure/brand/icon.png' width='28' style='width:28px; height:28px; object-fit:contain'/> <span style='font-size:32px'>🌡️ 💨 👤 🌧️</span><br/><b>Sensors</b><br/>sun, wind, rain, temperature,<br/>windows, presence, calendars"]
  U["<span style='font-size:32px'>🤖 👤 📱</span><br/><b>Control</b><br/>automations, scripts, users:<br/>modes, buttons, actions"]
  L["<img src='https://raw.githubusercontent.com/schnidrig/ha-shade_control/main/custom_components/shade_control/brand/icon.png' width='56' style='width:56px; height:56px; object-fit:contain'/><br/><b>Rule logic</b><br/>shade_control:<br/>a rule list per blind"]
  A["<span style='font-size:32px'>🪟 ⛱️</span><br/><b>Actuators</b><br/>blinds and awnings<br/>(cover entities)"]
  E["<span style='font-size:32px'>🎯 ✋ 🍂 🛡️</span><br/><b>Status and monitoring</b><br/>target and why, override,<br/>season, wind and rain protection"]
  S --> L
  U --> L
  L -- commands --> A
  A -. manual moves .-> L
  L --> E
  classDef outside stroke-dasharray: 5 5
  class S,U,A outside
```

A shading solution has five parts. shade_control is the rule logic in the
middle, and it gives the status entities. The other parts (dashed) come from
other integrations or from you.

**Sensors** say what is going on: sun on the window, wind, rain,
temperature, open windows, presence, calendars. They are left out of
shade_control on purpose. That keeps the logic simple, and lets you pick the
best integration for each input: a sun sensor such as
[sun_exposure](https://github.com/schnidrig/ha-sun_exposure), presence
detection, window contacts, a wind or rain sensor, a weather service.
shade_control only needs the entity each one gives.

**Control** is what automations, scripts and users want. Each blind has a
mode:

- `auto`: the sensors and the rules decide.
- `open`, `closed`, `shade`: that position, regardless of what the sensors say.
- `manual`: shade_control leaves the blind alone.

There is also an on/off switch for the whole automation (the master
switch; off, it only shows what it would do), and a re-send button per
blind and for the whole house. All of it
works from a dashboard, a script or an automation.

**Rule logic** is shade_control. A sensor only states a fact, for example
that the sun shines on the window; the rules decide what to do about it.
Each blind has a rule list. Its rows are checked from top to bottom: the
first row whose condition is true sets the target, and the rows below it
are ignored. Out of the box, the default rule list works with no edits:

- wind and rain protection, in every mode and with the automation off
- modes set by hand, and a manual override after someone moves a blind by hand
- sun: shade while the sun shines on the window in the shading season.
  On blinds with slats, the slats can tilt just enough to block direct
  sun, so as much daylight as possible gets in.
- heat: in hot weather, close fully where the sun shines in
- otherwise: open

Every row can be changed, moved or deleted, and you add your own from any
entity or Home Assistant condition. Recipes for common needs are built in:

- night, from dusk until 07:30: close when nobody is home (in hot weather
  lowered with the slats open), hold when someone is
- dawn: what someone lowered stays down until they raise it; bedrooms
  close fully at dawn and stay closed until raised
- morning: stay closed until the wake-up time, on workdays and at weekends
- early morning in hot weather: stay closed to keep the cool in
- calendar: shade while a calendar event runs
- hot weather, someone home: shade as usual instead of closing fully, so
  the room keeps some daylight
- door lockout: hold while the door is open
- night cooling: in hot weather, open at night when the window is open
- glare: shade while the TV is on and the sun shines in

One row covers every blind. See [the rule list](docs/rules.md). To check
your rules, [test mode](docs/testing.md) lets you set a blind's inputs by
hand and shows what it would do.

**Actuators** are the blinds and awnings: covers from their own
integrations. shade_control sends commands one after another, with a
gap between them, and works with any cover, including one-way radio
motors. It notices when someone moves a blind by hand and then, for a while,
moves that blind only for wind and rain protection (a manual override).

**Status and monitoring** are shade_control's own entities: what each blind
should do and why, overrides, the seasons, and wind and rain protection.
Dashboards and other automations can use them.

## Control or rules?

Control and rules can do much the same, so there are two ways to set
shade_control up. You can also mix them.

- **Simple rules, the rest by control.** Keep the rule list to shading
  and protection, and let your automations set the modes: when you go to
  bed, when you are on holiday, when you sleep in. Good if you already
  know these things in Home Assistant, or like to keep them in
  automations.
- **Rules only.** Leave the modes on `auto` and let the rules work it out
  themselves: from presence, the time, dawn and dusk, and how the blinds
  were moved by hand (for example, a blind lowered at night stays down
  until someone raises it, so a late morning needs nothing). It takes
  more rows to set up, but then you can forget about it.

[Example: set and forget](docs/example-set-and-forget.md) shows a real
house set up with rules only, and why each row is there.

## What you get

Each blind is a device in its cover's area. `<blind>` is the cover's object
id: `cover.living_room` gives `select.living_room_mode`.

| Entity or action | What it is |
|---|---|
| **Per blind** | |
| `select.<blind>_mode` | The mode: `auto`, `open`, `closed`, `shade` or `manual`. An awning's are labelled In and Out. |
| `sensor.<blind>_target` | What the rules ask for, and in its attributes why. |
| `binary_sensor.<blind>_override` | On while the blind's manual override is on: a move by hand counted, and the default row *Manual override* holds the blind. |
| `button.<blind>_resend` | Re-sends the target (and ends an override). |
| `button.<blind>_override_reset` | Ends an override. |
| `cover.<blind>` or `cover.<blind>_wrapper` | The [paced cover](docs/paced-covers.md): the cover, with a gap between commands. Use it in groups and dashboards. |
| **For the house** | |
| `switch.shade_control_automation` | The master switch: turns the whole automation on and off. |
| `binary_sensor.shade_control_shading_season` | On in the shading season. |
| `binary_sensor.shade_control_hot_season` | On in the hot season. |
| `binary_sensor.shade_control_wind_protection` | On while wind protection is active. |
| `binary_sensor.shade_control_rain_protection` | On while rain protection is active. |
| `button.shade_control_resend_all` | Re-sends every blind's target. |
| `cover.shade_control_all_blinds`, `…_all_awnings`, `…_floor_<floor>`, `…_facade_east` … | [Group covers](docs/paced-covers.md#group-covers): all blinds, all awnings, each floor (or area) and each facade as one cover. |
| **Actions** | Target blinds by entity, device, area, floor or label. |
| `shade_control.set_mode` | Sets the mode. |
| `shade_control.resend` | Re-sends the target. |

## Dashboard

Add a dashboard and pick **Shade Control** (Settings → Dashboards → Add
dashboard). Its **Blinds** page has, for everyone in the house:

- the master switch, wind and rain protection, the seasons and *Re-send
  all*; while the master switch is off (a simulation) a banner with a
  button to turn it on, while protection is on until when;
- how many blinds are open, partly open or closed, and open, stop and
  close (tap a group's name for its position and slats), for all blinds,
  each floor and each facade
  (from [sun_exposure](https://github.com/schnidrig/ha-sun_exposure)
  windows, or from labels); these moves count as moves by hand;
- the entities your rules look at, such as presence or a holiday helper;
- a card per blind: its target and why, the sun (with sun_exposure also
  until when, or when next, the view out of the window, folded away
  on a phone, and a bar of today: when the sun shone in, when clouds kept
  it out and when it can still come), a drawing of the blind with open, stop and
  close, the slats, the mode as buttons, the manual override after a move by hand
  (who moved it and from where to where, with *End*) and any errors.

The **Awnings** page (if you have awnings) has the same house card (its
banner says when wind or rain protection keeps them in), retract, stop
and extend for all awnings, and a card per awning.

The **Decisions** page shows, per blind, why it has its target: every
rule row and its state (the winning row marked), what is pending, the
last command, the entities it looks at, a button to send the target
again and, for admins, buttons to edit the controller's or the blind's
rules (they open the rule list in the integration's settings dialog;
closing it comes back); a day as lanes (target, sunshine, clear-sky sun with the rest of
the day as forecast, and the position, with a mark for each move by
hand: tap it for the details) and its log: what changed, with the row
and reason, the commands sent, each move by hand (who, from where to
where, and what it led to), mode changes and moves (tap a line for the
entity's own dialog); ‹ and › go back to earlier days (tap the
date to pick one), both together. At the top: the sensors behind the
seasons and protection, and the entities your rules look at with the rows
using them. Tap a blind's name on the other pages to see only that blind.

With [sun_exposure](https://github.com/schnidrig/ha-sun_exposure)
installed, its pages follow: today's sun, the views and the sunshine
detectors. The dashboard follows blinds and awnings being added, renamed
or moved.

The cards also work on your own dashboards: *Add card*, then *Shade
Control blind*, *why*, *timeline* or *log* (pick the blind: its paced cover),
*Shade Control groups*, *house*, *rule inputs* or *sensors*. Nothing to
install.

```yaml
type: custom:shade-control-blind-card
blind: cover.living_room
name: Living room   # optional
```

```yaml
type: custom:shade-control-groups-card
title: Several blinds at once           # optional
groups:                                 # optional: all groups by default
  - cover.shade_control_all_blinds
  - name: Bedrooms
    covers: [cover.bedroom_1, cover.bedroom_2]
```

```yaml
type: custom:shade-control-status-card
```

```yaml
type: custom:shade-control-timeline-card   # or shade-control-why-card
blind: cover.living_room
start: 5    # optional: the hours shown, default 0 to 24
end: 22
```

```yaml
type: custom:shade-control-log-card
blind: cover.living_room
hours: 24   # optional: how far back
```

Options of the dashboard (edit it, then the raw configuration):

```yaml
strategy:
  type: custom:shade-control
  facades:            # without sun_exposure: facades by label
    east: label_east
    west: label_west
  inputs:
    hide: [binary_sensor.not_worth_showing]
    add: [person.alex]  # behind zone.home, say
```

## Installation

**With HACS:** add `https://github.com/schnidrig/ha-shade_control` as a custom
repository of type *Integration*, download *Shade Control*, and restart Home
Assistant.

**Manually:** copy `custom_components/shade_control` into the
`custom_components` folder of your configuration, and restart.

## Getting started

Settings come in two levels. The **controller** (the integration entry)
holds the defaults and the rule list for all blinds. Each **blind** follows
them, except where you give it its own value.

1. **Settings > Devices & services > Add integration > Shade Control.**
   This sets up the controller. Pick:
   - the covers (blinds and awnings)
   - a shading season sensor (optional)
   - a wind sensor (optional)
   - a rain sensor (optional)
   - occupancy sensors, on while someone is home (optional)
2. Check each blind: **Shade Control > the blind > ⋮ > Reconfigure**.
   Pick the following. With sun_exposure, the sensors are already picked
   from the window's sun_exposure sensors: just check them.
   - the sun sensor (sun_exposure: *Sunshine*)
   - an "open delay only while …" sensor, optional (sun_exposure:
     *Clear-sky sun*)
   - the shade action, and for it, if needed:
     - a profile angle sensor, for slats that block the sun
       (sun_exposure: *Profile angle*)
     - an open limit sensor, for a lift that follows it (sun_exposure:
       *Clear-sky open limit*)
   - what manual moves do
3. Start with the default rule list: it works as it is. Leave the blinds
   on *auto*, so the rules decide.
4. Add your own rows when you need them: **Configure > Rule list > Add a
   row from a recipe**.

Wondering why a blind did something? Look at its target sensor's `rule` and
`trace` attributes, or use **Configure > Test a blind**.

## Documentation

Setting up:

- [With sun_exposure](docs/sun-exposure.md): the sun sensors for each window
- [Migrating from automations or a blueprint](docs/migrating.md)
- [Example: set and forget](docs/example-set-and-forget.md): a whole
  house, and why each row is there

How it works:

- [The rule list](docs/rules.md): the default list, timing, recipes
- [Shade actions and commands](docs/shade-actions.md): positions, tilt,
  blocking the sun, position limits
- [Wind, rain, seasons and master switch](docs/wind-and-season.md)
- [Manual override](docs/manual-override.md)
- [Changing modes](docs/modes.md): from a dashboard, a script or an
  automation
- [Paced covers](docs/paced-covers.md)

Troubleshooting:

- [Why did my blind do that?](docs/rules.md#why-did-my-blind-do-that):
  the target sensor shows which row decided, and why
- [Test mode](docs/testing.md): set a blind's inputs by hand and see what
  it would do

For developers: [Development](docs/development.md)

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
