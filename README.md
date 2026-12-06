# Shade Control

A Home Assistant integration that turns modes, sensors and conditions into
reliable commands for blinds and awnings.

You add each blind once, pick the sensor that says "shade now", and
shade_control does the rest. It applies a shading season, shade and open delays,
wind protection, manual-override detection and your own time, presence or
calendar rules. It sends each command once, paced, and re-sends when you ask.
It works with any cover, including one-way radio motors whose controller
can't confirm a command.

## What you get

Per blind (one device each, in the cover's area):

| Entity | What it is |
|---|---|
| `select.<blind>_mode` | `manual` / `open` / `closed` / `shade` / `auto` (sun mode). Selecting a mode always re-sends it, even the same one. |
| `sensor.<blind>_target` | What the rules ask for: `open`, `closed`, `shade`, `protected` or `hold`. Attributes say why: the winning rule, a trace of every rule, the last command. |
| `binary_sensor.<blind>_override` | On while a manual move pauses the blind. |
| `button.<blind>_resend` | Re-sends the target (and ends an override). |
| `button.<blind>_override_reset` | Ends an override. |

For the house: `switch.shade_control_automation` (master switch),
`binary_sensor.shade_control_shading_season`,
`binary_sensor.shade_control_hot_season`,
`binary_sensor.shade_control_wind_protection`, `button.shade_control_resend_all`.

Actions: `shade_control.set_mode` and `shade_control.resend`, targeting blinds
by entity, device, area, floor or label. Both always re-send.

`<blind>` is the cover's object id: `cover.living_room` gives `select.living_room_mode`.

## One job, done well

shade_control's job: **turn modes, sensors and conditions into reliable cover
commands.**

| Done by shade_control | Left to other modules |
|---|---|
| Rule list per blind (conditions → target), modes, shading season, delays, wind protection, manual override, awning mapping | Whether the sun shines in: [sun_exposure](https://github.com/schnidrig/ha-sun_exposure), a lux threshold, a weather template, anything binary |
| Reliable commands for one-way covers: forced re-send, dedup, pacing, catch-up | The facts conditions use: presence, calendars, the Workday sensor, `input_datetime` helpers |
| Its own entities (mode, target, override, re-send, master, season, protection) | Scenes, dashboards, wind and rain measurement, window geometry |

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
   Pick your covers, the shading season sensor (optional) and wind sensors
   (optional). shade_control looks up the sensors for each cover in the
   registries (with sun_exposure: the window's *Sunshine*, *Clear-sky sun*,
   *Profile angle* and *Clear-sky open limit*) and shows what it found.
   Awnings are recognised by their device class.
2. Check each blind (**Shade Control > the blind > ⋮ > Reconfigure**): the
   shade sensor, and the optional "Open delay only while …" sensor (with
   sun_exposure: *Clear-sky sun*). The next step chooses the shade action
   and what manual moves do; the last one asks only for the values those
   choices need.
3. Leave the modes on *auto*. The default rule list works as it is: shade
   while the shade sensor is on and it is shading season, close fully
   instead in the hot season (from a 20 °C mean), open otherwise, with a
   15-minute open delay.
4. Add your own rows when you need them: **Configure > Rule list > Add a row
   from a recipe** (evening, mornings, calendar, glare, …).

Wondering why a blind did something? Look at its target sensor's `rule` and
`trace` attributes.

## Documentation

- [The rule list](docs/rules.md): how decisions are made, the default list,
  timing, recipes (weekdays, Workday, calendars), YAML.
- [Shade actions and commands](docs/shade-actions.md): favourite position,
  position, tilt, awnings, tilt that blocks the sun, lift that follows the
  open limit, pacing, and how blinds follow the controller's defaults.
- [Manual override](docs/manual-override.md)
- [Wind, seasons and master switch](docs/wind-and-season.md)
- [With sun_exposure](docs/sun-exposure.md)
- [Migrating from automations or a blueprint](docs/migrating.md)
- [Development](docs/development.md)

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
