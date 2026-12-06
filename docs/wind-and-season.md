# Wind, seasons and master switch

## Wind protection

Any binary sensors that should retract everything (wind, rain, …), plus a
hold time after they clear (default 10 min). A blind can have extra sensors
of its own (e.g. a terrace awning), added to the controller's.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Calm
    Calm --> Windy: any wind sensor on
    Windy --> Hold: all wind sensors off
    Hold --> Windy: any wind sensor on
    Hold --> Calm: hold time elapsed
    note right of Hold: protection stays on during Hold
```

- Protection overrides every mode, `manual` included, and acts even while
  the master switch is off. Blinds open, awnings retract.
- Unknown or unavailable sensors keep their last state.
- A mode set during protection is stored and applies when it clears.
- When protection clears, `manual` blinds stay where the wind put them; all
  others get their target again, re-sent.
- `binary_sensor.shade_control_wind_protection` is on during protection,
  hold time included. It's a status, not an alarm: it has no device class,
  so it doesn't appear among the security entities.

## Shading season

Sun shading runs only in shading season
(`binary_sensor.shade_control_shading_season`). Outside it the blinds stay
open, so the sun can warm the house when it's cold. Its input is either:

- a **numeric sensor**, e.g. the heat pump's 24 h mean outdoor temperature,
  with a threshold (default 16 °C) and a hysteresis (default 1 K): the
  season ends below threshold − hysteresis and starts again from the
  threshold; or
- **any binary sensor** (or `input_boolean`), used as it is (on = shading
  season), e.g. a season switch.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> InSeason: no reading yet
    InSeason --> OutOfSeason: T < threshold - hysteresis
    OutOfSeason --> InSeason: T >= threshold
```

Without a sensor, it is always shading season. Unknown keeps the last state.
A blind with *Ignore shading season* shades all year: for it, rows don't
need *In shading season*. *Outside shading season* is still the real
season for every blind, so rows for the cold half of the year work for it
too.

## Hot season

In heat the default list closes blinds fully, slats too, wherever the sun
shines in (the *Heat: close fully* row, above the *Sun: shade* row). The hot season
(`binary_sensor.shade_control_hot_season`) says when. Its input is either:

- a **numeric sensor** with its own threshold (default **20 °C**) and
  hysteresis (default 1 K), working as for the shading season; or
- **any binary sensor** used as it is (on = hot season), e.g. your own
  heat-wave template.

Without a sensor of its own, it uses the shading season's sensor if that is
a temperature (with the hot threshold). A binary shading season sensor says
nothing about heat: then it's never hot season. Until the first reading it
isn't hot season; unknown keeps the last state.

The default of 20 °C comes from a house where, measured over two summers,
the bedrooms passed 25 °C on most days from a 24 h mean outdoor
temperature of 19–20 °C, and on every day from 24 °C. Raise the threshold
if you only want it in real heat waves.

The shading season and the hot season are separate facts, each from its
own reading. With the same temperature and a higher threshold, hot season
is always shading season too. *Ignore shading season* doesn't affect the
hot season. Rows can use both (*In / outside shading season*, *In / outside
hot season*), e.g. the "Hot morning" and "Heat, someone home" recipes.

## Master switch

`switch.shade_control_automation`, kept across restarts.

- **Off**: no commands except wind protection. Modes can still change.
  Manual moves aren't detected.
- **On**: every blind's target is re-sent.
