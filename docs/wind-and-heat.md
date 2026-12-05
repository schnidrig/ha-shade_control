# Wind, heat gate and master switch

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

## Heat gate

Shading in sun mode runs only while the gate is open
(`binary_sensor.shade_control_shading_allowed`). Its input is either:

- a **numeric sensor**, e.g. the heat pump's 24 h mean outdoor temperature,
  with a threshold (default 16 °C) and a hysteresis (default 1 K): blocked
  below threshold − hysteresis, allowed again from the threshold; or
- **any binary sensor** (or `input_boolean`), used as it is, e.g. a season
  switch.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Allowed: no reading yet
    Allowed --> Blocked: T < threshold - hysteresis
    Blocked --> Allowed: T >= threshold
```

Without a sensor, shading is always allowed. Unknown keeps the last state. A
blind with *Ignore heat gate* shades regardless. Rows can use the gate too
(*Heat gate allowed / blocked*), e.g. the "Hot morning" recipe.

## Master switch

`switch.shade_control_automation`, kept across restarts.

- **Off**: no commands except wind protection. Modes can still change.
  Manual moves aren't detected.
- **On**: every blind's target is re-sent.
