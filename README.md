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

Selecting a mode always re-sends it, even the same one. Besides the modes
there are:

- an on/off switch for the whole automation (the master switch). Off, no
  blind is moved; on again, every blind gets its target re-sent.
- a re-send button per blind and one for the whole house.

By default, wind and rain protection act in every mode and with the switch
off; like every rule, that can be changed. All of it works from a
dashboard, a scene, an automation or the `shade_control.set_mode` and
`shade_control.resend` actions.

**Rule logic** is shade_control. A sensor only states a fact, for example
that the sun shines on the window; the rules decide what to do about it.
Each blind has a rule list. Its rows are checked from top to bottom: the
first row whose condition is true sets the target, and the rows below it
are ignored. Out of the box, the default rule list works with no edits:

- wind and rain protection, in every mode and with the automation off
- modes set by hand, and a pause after someone moves a blind by hand
- sun: shade while the sun shines on the window in the shading season, with
  shade and open delays. Shade sets the lift and, on blinds with slats,
  the tilt. The lift can go down only as far as needed to keep direct sun
  out of the room beyond a set depth, and the slats can tilt just enough to
  block direct sun, so as much daylight as possible gets in.
- heat: in hot weather, close fully where the sun shines in. Hot weather
  is the hot season: by default from a 24 h mean outdoor temperature of
  20 °C, or any sensor of yours, such as a heat-wave alert
- otherwise: open

You're not limited to that. The rules are open: every row, the default ones
included, can be changed, moved or deleted, and you add your own from any
entity or Home Assistant condition. No logic fits every home: each
installation has different sensors and covers, and the people who live
there want different things. Recipes for common needs are built in, ready
to add and adapt:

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

Presence at home, or a blind's own room sensor, and a blind's window
sensors are known to every row, so one row covers every blind. See
[the rule list](docs/rules.md).

To check your rules, [test mode](docs/testing.md) lets you set a blind's
inputs by hand (sun, window, seasons, wind, presence and more) and shows
the target, the row that set it and the command. Simulate it, with nothing
sent, or execute it, and the blind really moves.

**Actuators** are the blinds and awnings: covers from their own
integrations, such as your blind controller's. shade_control sends each
command once, paced, and re-sends when you ask. It works with any cover,
including one-way radio motors whose controller can't confirm a command. It
also watches the covers, so it notices when someone moves a blind by hand
and can pause that blind.

**Status and monitoring** are shade_control's own entities: what each blind
should do and why, overrides, the seasons, and wind and rain protection.
Dashboards and other automations can use them.

## What you get

Each blind is a device in its cover's area. `<blind>` is the cover's object
id: `cover.living_room` gives `select.living_room_mode`.

| Entity or action | What it is |
|---|---|
| **Per blind** | |
| `select.<blind>_mode` | The mode (see *Control* above): `auto`, `open`, `closed`, `shade` or `manual`. Selecting a mode always re-sends it, even the same one. |
| `sensor.<blind>_target` | What the rules ask for: `open`, `closed`, `shade`, `protected` or `hold`. Attributes say why: the row that set it, a trace of every row, the last command. |
| `binary_sensor.<blind>_override` | On while a manual move pauses the blind. |
| `button.<blind>_resend` | Re-sends the target (and ends an override). |
| `button.<blind>_override_reset` | Ends an override. |
| `cover.<blind>` or `cover.<blind>_wrapper` | The [paced cover](docs/paced-covers.md): the original's state, commands through the send queue. Use it in cover groups, area and floor targets and dashboards to get the pause between commands. With *Hide the original cover* it takes the original's ID (the original becomes `…_raw`, hidden). |
| **For the house** | |
| `switch.shade_control_automation` | The master switch: turns the whole automation on and off. |
| `binary_sensor.shade_control_shading_season` | On in the shading season. |
| `binary_sensor.shade_control_hot_season` | On in the hot season. |
| `binary_sensor.shade_control_wind_protection` | On while wind protection is active. |
| `binary_sensor.shade_control_rain_protection` | On while rain protection is active. |
| `button.shade_control_resend_all` | Re-sends every blind's target. |
| **Actions** | Target blinds by entity, device, area, floor or label. Both re-send. |
| `shade_control.set_mode` | Sets the mode. With `send: false` it sends nothing and takes the blinds as they are. |
| `shade_control.resend` | Re-sends the target. |

## Installation

**With HACS:** add `https://github.com/schnidrig/ha-shade_control` as a custom
repository of type *Integration*, download *Shade Control*, and restart Home
Assistant.

**Manually:** copy `custom_components/shade_control` into the
`custom_components` folder of your configuration, and restart.

## Getting started

Settings come in two levels. The **controller** (the integration entry)
holds the defaults and the rule list for all blinds. Each **blind** follows
them, except where you give it its own value or its own version of a rule
row; it keeps following later changes to everything else. See
[controller defaults](docs/shade-actions.md#controller-defaults) and
[per-blind differences](docs/rules.md#per-blind-differences).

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

- [Changing modes](docs/modes.md): dashboard, the `set_mode` action,
  scripts for groups of blinds, setting a mode without sending.
- [The rule list](docs/rules.md): how decisions are made, the default list,
  window and room sensors, timing, recipes (weekdays, Workday, calendars),
  YAML.
- [Shade actions and commands](docs/shade-actions.md): favourite position,
  position, tilt, awnings, tilt that blocks the sun, lift that follows the
  open limit, position limits (e.g. a cat flap), pacing, and how
  blinds follow the controller's defaults.
- [Manual override](docs/manual-override.md)
- [Paced covers](docs/paced-covers.md): HA's cover groups, area and floor
  targets with the pause between commands; hiding the original cover.
- [Test mode](docs/testing.md): set a blind's inputs by hand, simulated or
  executed on the blind.
- [Wind, rain, seasons and master switch](docs/wind-and-season.md)
- [With sun_exposure](docs/sun-exposure.md)
- [Migrating from automations or a blueprint](docs/migrating.md)
- [Development](docs/development.md)

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
