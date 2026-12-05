# Wind, shading season and master switch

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
A blind with *Ignore shading season* shades all year. Rows can use the
season too (*In / outside shading season*), e.g. the "Hot morning" recipe.

## Master switch

`switch.shade_control_automation`, kept across restarts.

- **Off**: no commands except wind protection. Modes can still change.
  Manual moves aren't detected.
- **On**: every blind's target is re-sent.
