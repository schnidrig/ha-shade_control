# Wind, rain, seasons and master switch

## Wind protection

Binary sensors that should open every blind and retract every awning, and
a hold time after they clear (default 10 min). A blind can have extra
sensors of its own (e.g. a terrace awning).

- It acts in every mode, `manual` included, and with the master switch off.
- When it ends, every blind gets its target again; blinds in `manual` stay
  where they are.
- `binary_sensor.shade_control_wind_protection` is on while it acts.

![The Awnings page of the dashboard in a storm. A banner at the top: "Wind protection is on: the awnings are retracted." Below it the chips: Automation on, Wind protection on (highlighted in purple), Rain protection off, Shading season on, Hot season off, and Re-send all. Then All awnings, 4 awnings, 4 in, with Retract, Stop and Extend. Then the cards of the Kitchen, Living Room and Terrace Awning, each with the target "Protected: in" from row 1 "Wind protection", a bar of today's sun, the awning drawn in, and its mode on Auto. At the Living Room and the Terrace Awning the sun shines now.](wind-protection.png)

*A storm: wind protection keeps the awnings in, although the sun shines on
the terrace and the awnings are on auto.*

## Rain protection

Awnings and fabric screens must retract in rain; slatted blinds can stay
down. So rain has its own sensors:

- **Rain sensors** (controller settings).
- **Rain hold time** (default 30 min), as fabric takes time to dry.
- **Protect from rain** (each blind's settings): on for awnings, off for
  blinds. Turn it on for fabric screens.

Otherwise it works like wind protection.
`binary_sensor.shade_control_rain_protection` is on while it acts.

![The Awnings page during a shower in hot weather. The banner: "Rain protection is on: the awnings are retracted." The chips: Automation on, Wind protection off, Rain protection on (highlighted in purple), Shading season on, Hot season on. The Kitchen, Living Room and Terrace Awning: target "Protected: in" from row 2 "Rain protection", clouds now, a bar of today with the sun between clouds earlier and more clear-sky sun to come, the awning drawn in, mode Auto.](rain-protection.png)

*A shower on a hot day: rain protection keeps the awnings in. The blinds,
which don't have Protect from rain, go on shading as before.*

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

From a 24 h mean outdoor temperature of about 20 °C, rooms in many
houses get warm. Raise it if you only want it in real heat waves; lower
it for rooms that heat up early, such as under the roof.

![The card "Sensors for seasons and protection" on the Decisions page of the dashboard. Four tiles: Shading season, on, sensor: none. Hot season, on, outdoor temperature 24 h mean 27.5 °C, on from 20 °C, off below 19 °C. Wind protection, off, strong wind: safe. Rain protection, off, rain: dry.](seasons-sensors.png)

*The sensors behind the seasons and protection, on the dashboard's
Decisions page. This house has no shading season sensor, so it's always
shading season; the hot season is on at a 24 h mean of 27.5 °C, and goes
off below 19 °C.*

## Setting the season by hand

`select.shade_control_season`, on the dashboard the chip *Season*, decides
both seasons for the whole house:

| Season | Shading season | Hot season | Where the sun shines in, with the default list |
|---|---|---|---|
| **Automatic** | as its sensor says | as its sensor says | as described above |
| **No shading** | off | off | the blinds stay open, awnings stay in |
| **Shading** | on | off | the blinds shade |
| **Heat** | on | on | the blinds close fully, awnings go fully out |

- It stays as you set it, also across restarts, until you choose
  *Automatic* again. The chip shows a hand until then.
- The blinds follow at once, without the shade and open delays. Blinds
  with a mode set by hand stay as they are, and wind and rain protection
  still act. A blind moved by hand follows if its target changes ([When
  it ends](manual-override.md#when-it-ends)).
- It works without season sensors too.
- A blind with *Ignore shading season* shades under *No shading* as well.

## Master switch

`switch.shade_control_automation`. A new installation starts with it
off; after that it keeps its state, also across restarts.

- **Off**: the rules run as a simulation. No blind moves, except for wind
  and rain protection. The target sensors show what each blind would do,
  for example `closed_simulation`. Let it run for a day and read the
  history before turning it on.
- **On**: every override ends and every blind gets its target again.

![The top of the Blinds page with the master switch off, and the first three blind cards. A banner: "Simulation: the automation is off, so nothing is sent. The targets show what would be sent. Wind and rain protection still act.", with the button "Turn automation on". Below it the chips: Automation off, Wind protection off, Rain protection off, Shading season on, Hot season off, and Re-send all. The cards have dashed borders and dashed targets. Kitchen: "Hold (simulation)" from row 4 "Manual override", moved by hand from 100 to 0 % open. Office: "Open (simulation)" from row 13 "Otherwise open". Living Room: "Hold (simulation)", moved by hand from 0 to 50 % open.](master-switch-off.png)

*Master switch off: the dashed targets show what the rules would do. Moves
by hand still count, as in the Kitchen and the Living Room.*

![The log of the Kitchen, newest first. 17:00: the blind is open. 17:00: target Open from row 13 "Otherwise open", re-sent. 17:00: manual override ended. 16:20: target "Hold (simulation)" from row 4 "Manual override", no command. 16:20: moved by hand (switch or remote) from 100 to 0 % open, manual override until the next target change. 16:00: target "Open (simulation)" from row 13, would be sent.](master-switch-on-log.png)

*The Kitchen's log: the switch goes off at 16:00 and on again at 17:00.
The override from 16:20 ends, and the blind gets its target again.*

Off works through row 3 of the default list, *Master switch off*, with
the target [simulation](rules.md#targets). Rows above it, wind and rain
protection, still act. Move the row to the top if the switch should stop
those too.
