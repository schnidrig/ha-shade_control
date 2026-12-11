# Wind, rain, seasons and master switch

## Wind protection

Binary sensors that should open every blind and retract every awning, and
a hold time after they clear (default 10 min). A blind can have extra
sensors of its own (e.g. a terrace awning).

- It acts in every mode, `manual` included, and with the master switch off.
- When it ends, every blind gets its target again; blinds in `manual` stay
  where they are.
- `binary_sensor.shade_control_wind_protection` is on while it acts.

## Rain protection

Awnings and fabric screens must retract in rain; slatted blinds can stay
down. So rain has its own sensors:

- **Rain sensors** (controller settings).
- **Rain hold time** (default 30 min), as fabric takes time to dry.
- **Protect from rain** (each blind's settings): on for awnings, off for
  blinds. Turn it on for fabric screens.

Otherwise it works like wind protection.
`binary_sensor.shade_control_rain_protection` is on while it acts.

## Shading season

The blinds shade only in the shading season
(`binary_sensor.shade_control_shading_season`). Outside it they stay open,
so the sun can warm the house. Its input is either:

- a **temperature**, e.g. the heat pump's 24 h mean outdoor temperature:
  shading season from 16 °C (with 1 K hysteresis); or
- **any on/off entity**, e.g. an `input_boolean`.

Without a sensor, it's always shading season. A blind with *Ignore shading
season* shades all year.

## Hot season

In the hot season (`binary_sensor.shade_control_hot_season`) the default
list closes blinds fully, slats too, wherever the sun shines in. Its input
is either:

- a **temperature**: hot season from 20 °C (with 1 K hysteresis). Without
  a sensor of its own, it uses the shading season's temperature; or
- **any on/off entity**, e.g. your own heat-wave template.

At 20 °C (24 h mean outdoor temperature), bedrooms pass 25 °C on most
days. Raise it if you only want it in real heat waves.

## Master switch

`switch.shade_control_automation`:

- **Off**: the rules run as a simulation. No blind moves, except for wind
  and rain protection. The target sensors show what each blind would do,
  for example `closed_simulation`. Let it run for a day and read the
  history before turning it on.
- **On**: every override ends and every blind gets its target again.

Off works through row 3 of the default list, *Master switch off*, with
the target [simulation](rules.md#targets). Rows above it, wind and rain
protection, still act. Move the row to the top if the switch should stop
those too.
