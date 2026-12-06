# Shade Control

A Home Assistant integration that turns modes, sensors and conditions into
reliable commands for blinds and awnings.

```mermaid
flowchart LR
  S["<b>Sensors</b><br/>sun, wind, rain, temperature,<br/>windows, presence, calendars"]
  U["<b>Automations and users</b><br/>actions, modes, buttons"]
  L["<b>Shading logic</b><br/>shade_control:<br/>takes all inputs, applies rules"]
  A["<b>Actuators</b><br/>blinds and awnings<br/>(cover entities)"]
  E["<b>Status entities</b><br/>target and why, override,<br/>season, wind and rain protection"]
  S --> L
  U --> L
  L -- commands --> A
  A -. manual moves .-> L
  L --> E
  classDef outside stroke-dasharray: 5 5
  class S,U,A outside
```

A shading solution has three parts. shade_control is the part in the middle:
it takes all inputs, applies the rules and sends commands to the covers. The
parts around it (dashed) come from other integrations or from you.

The inputs are of two kinds. Sensors say what is going on. Automations,
scripts and users say what they want: they set a blind's mode, press re-send
or switch the automation off, from a dashboard, a scene or the
`shade_control.set_mode` and `shade_control.resend` actions. Time is part of
the logic itself: time, weekday and calendar rules, and the shade and open
delays.

The covers are an input too: shade_control watches them, so it notices when
someone moves a blind by hand and can pause that blind. Besides the
commands, it gives its own status entities: what each blind should do and
why, overrides, the seasons, and wind and rain protection. Dashboards and other
automations can use them.

The sensors are left out on purpose. That keeps the logic in the middle
simple, and lets you pick the best integration for each input: a sun sensor
such as [sun_exposure](https://github.com/schnidrig/ha-sun_exposure),
presence detection, window contacts, a wind or rain sensor, a weather
service. shade_control only
needs the entity each one gives. The actuators are covers from their own
integrations, such as your blind controller's.

The shading logic isn't fixed, because no logic fits every home. Each
installation has different sensors and covers, and the people who live there
want different things. So the logic is a rule list per blind that you edit,
starting from a default that works as it is.

You add each blind once and pick its sensor, for example one that says the
sun shines on the window. The sensor only states a fact; shade_control decides
what to do about it. It applies a shading season, shade and open delays,
wind and rain protection, manual-override detection and your own time,
presence or calendar rules. Presence at home, or a blind's own room
sensor, and a blind's window sensors let one row cover every blind: hold
while the door is open, open for night cooling, close fully in heat while
nobody is there. It sends each command once, paced, and re-sends when you ask.
It works with any cover, including one-way radio motors whose controller
can't confirm a command.

## What you get

Per blind (one device each, in the cover's area):

| Entity | What it is |
|---|---|
| `select.<blind>_mode` | `manual` (holds: shade_control doesn't move the blind) / `open` / `closed` / `shade` (that position, whatever the sensors say) / `auto` (the sensors decide: sun, heat, time, presence, as the rule list says). Wind and rain protection and the master switch act in every mode. Selecting a mode always re-sends it, even the same one. |
| `sensor.<blind>_target` | What the rules ask for: `open`, `closed`, `shade`, `protected` or `hold`. Attributes say why: the winning rule, a trace of every rule, the last command. |
| `binary_sensor.<blind>_override` | On while a manual move pauses the blind. |
| `button.<blind>_resend` | Re-sends the target (and ends an override). |
| `button.<blind>_override_reset` | Ends an override. |
| `cover.<blind>` or `cover.<blind>_wrapper` | The [paced cover](docs/paced-covers.md): the original's state, commands through the send queue. Use it in cover groups, area and floor targets and dashboards to get the pause between commands. With *Hide the original cover* it takes the original's ID (the original becomes `…_raw`, hidden). |

For the house: `switch.shade_control_automation` (master switch),
`binary_sensor.shade_control_shading_season`,
`binary_sensor.shade_control_hot_season`,
`binary_sensor.shade_control_wind_protection`,
`binary_sensor.shade_control_rain_protection`, `button.shade_control_resend_all`.

Actions: `shade_control.set_mode` and `shade_control.resend`, targeting blinds
by entity, device, area, floor or label. Both always re-send.

`<blind>` is the cover's object id: `cover.living_room` gives `select.living_room_mode`.

## One job, done well

shade_control's job: **turn modes, sensors and conditions into reliable cover
commands.**

| Done by shade_control | Left to other modules |
|---|---|
| Rule list per blind (conditions → target), modes, shading season, delays, wind and rain protection, manual override, awning mapping | Whether the sun shines in: [sun_exposure](https://github.com/schnidrig/ha-sun_exposure), a lux threshold, a weather template, anything binary |
| Reliable commands for one-way covers: forced re-send, dedup, pacing, catch-up | The facts conditions use: presence, calendars, the Workday sensor, `input_datetime` helpers |
| Its own entities (mode, target, override, re-send, master, season, protection) | Scenes, dashboards, wind and rain measurement, window contacts, presence detection, window geometry |

Every input is an entity you choose or a standard Home Assistant condition.
Nothing depends on sun_exposure; it's simply the best fit.

## Installation

**With HACS:** add `https://github.com/schnidrig/ha-shade_control` as a custom
repository of type *Integration*, download *Shade Control*, and restart Home
Assistant.

**Manually:** copy `custom_components/shade_control` into the
`custom_components` folder of your configuration, and restart.

## Getting started

1. **Settings > Devices & services > Add integration > Shade Control.**
   Pick your covers, the shading season sensor (optional), wind and
   rain sensors (optional), and occupancy sensors, on while someone is
   home (optional). shade_control looks up the sensors for each
   cover in the registries (with sun_exposure: the window's *Sunshine*,
   *Clear-sky sun*, *Profile angle* and *Clear-sky open limit*; window and
   occupancy sensors by their device class, in the cover's area) and shows
   what it found.
   Awnings are recognised by their device class.
2. Check each blind (**Shade Control > the blind > ⋮ > Reconfigure**): the
   sun sensor, and the optional "Open delay only while …" sensor (with
   sun_exposure: *Clear-sky sun*). The next step chooses the shade action
   and what manual moves do; the last one asks only for the values those
   choices need.
3. Leave the modes on *auto*. The default rule list works as it is: shade
   while the sun sensor is on and it is shading season, close fully
   instead in the hot season (from a 20 °C mean), open otherwise, with a
   15-minute open delay.
4. Add your own rows when you need them: **Configure > Rule list > Add a row
   from a recipe** (evening, mornings, calendar, glare, …).

Wondering why a blind did something? Look at its target sensor's `rule` and
`trace` attributes. To try other inputs, use **Configure > Test a blind**.

## Documentation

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
