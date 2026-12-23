# Awnings

Everything else in Shade Control works without this page. An awning is a
blind with the kind *Awning*: it goes out for `shade` and in for
everything else ([Which covers work](covers.md#awnings)). That is all
most awnings need. Read on when you want the awning to go out just as far
as needed, or the blinds behind it to stay up while it shades.

## Getting started

1. In [sun_exposure](https://github.com/schnidrig/ha-sun_exposure),
   describe the awning (its [awnings
   page](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/awnings.md)).
   It gives the awning a *Clear-sky extension* and the windows under it an
   *Open limit with awning*.
2. Add the awning as a blind, kind *Awning*. Shade Control fills in the
   extension sensor from sun_exposure. Set the shade action to **Follow the
   extension sensor**.
3. Edit the blinds behind it. In *Lift that follows the open limit* they
   get the **Open-limit sensor with awning** and **Shaded by**, also
   filled in from sun_exposure.
4. Choose an [awning strategy](#awning-strategy), or leave it on *Auto*.

Each step works without the next: an awning that follows the extension
with nothing behind it, or a blind behind an awning that you move by hand.

## Follow the extension

With the shade action **Follow the extension sensor**, the awning goes as
far out as the sensor says (sun_exposure's *Clear-sky extension*, or any
sensor in %). The safe side for an awning is further out, so:

- the position is rounded up to the step (*Move only from a change of
  at least*, default 5 %);
- it goes further out at any change, comes in only by a whole step, and
  at most every *Move at most every* (default 10 min);
- while the sensor is unknown, it takes the fixed *Awning position*.

When the sun leaves, the rule list's target changes and the awning comes
in as before.

## Settings of an awning

In the awning's settings, section *Awning*:

| Setting | |
|---|---|
| **Extension sensor** | What *Follow the extension sensor* follows. |
| **Furthest out** | Never further out (a pergola, plants), also when moved by hand: a move beyond it is sent back. |
| **Least out** | While shading, at least this far out. |
| **Valance cover**, **Valance sensor** | A [motorised valance](#motorised-valance). |
| **Dry after rain** | Minutes out to [dry after rain](#dry-after-rain). Empty: off. |
| **Own strategy rows** | [Auto](#auto-the-strategy-rows) rows for this awning only. |

Wind and rain protection always bring the awning in, whatever the limits.

## Motorised valance

A valance with its own motor follows its sensor (sun_exposure's
*Clear-sky valance*, in % down) while the awning follows the extension.
For everything else (in, wind, rain, another shade action) it comes up,
before the awning comes in.

## Dry after rain

Fabric rolled up wet gets mildew. With **Dry after rain** set, an awning
that rain protection took in while it was out is wet. Once rain
protection has ended (after its hold time, so it has been dry for a
while) and there is no wind, it goes fully out for the minutes set, then
back to its target. Rain again starts over; an awning that was in when
the rain came stays dry.

It works through row 7 of the [default list](rules.md#the-default-list),
*Dry after rain* (blind condition *Drying after rain*), below the modes:
a mode set by hand, the master switch off and a manual override come
first. Wind protection is above it and still wins.

## Awning strategy

Each awning has a strategy, `select.<awning>_awning_strategy`, set like a
[mode](modes.md): from a dashboard, a script or an automation. It says
how the awning and the blinds behind it work together:

| Strategy | Awning | Blinds behind it |
|---|---|---|
| **Awnings first** | follows the rules | follow the open limit **with** the awning: stay open longer |
| **Blinds only** (e.g. nobody home) | stays in | follow the open limit without the awning |
| **Both** (high heat) | follows the rules | follow the open limit without the awning: shade as if there were none |
| **Awnings by hand** | Shade Control doesn't move it | follow the open limit with the awning, wherever it is |
| **Auto** (default) | the [strategy rows](#auto-the-strategy-rows) choose one of the four | |

A strategy chosen by hand stays until *Auto* is chosen again. Choosing
always re-sends, even the same strategy.

```yaml
action: shade_control.set_awning_strategy
target:
  entity_id: select.terrace_awning_awning_strategy
data:
  strategy: blinds_only
```

The strategy works through two rows of the [default
list](rules.md#the-default-list), below the modes and drying: *Awning strategy:
blinds only* → in, and *Awning strategy: awnings by hand* → hold. Their
blind conditions are true for awnings only. Wind and rain protection and
a mode set by hand are above them and still win. Like every row they can
be changed or deleted. A rule list edited before these rows existed
doesn't have them (nor *Dry after rain*): add them with the conditions
*Awning strategy: …* and *Drying after rain*.

### Auto: the strategy rows

With *Auto*, the first strategy row that applies chooses, as in the rule
list (blind conditions and conditions, without waits and keeps). None
applies: *Awnings first*. The default rows:

| # | When | Strategy |
|---|---|---|
| 1 | in hot season | Both |
| 2 | not occupied | Blinds only |
| 3 | always | Awnings first |

Change them in **Configure > Awnings** (shown once there is an awning),
as YAML; an awning can have its own in its settings:

```yaml
- name: Hot season: both
  blind_conditions: [hot]
  target: both
- name: Nobody home: blinds only
  blind_conditions: [not_occupied]
  target: blinds_only
- name: Otherwise awnings first
  target: awnings_first
```

The strategy select shows *Auto*; its attributes say which strategy Auto
chose and by which row. The [blind card](dashboard.md#the-blind-card)
shows the strategy as buttons below the modes, with that line.

## Blinds behind an awning

A blind with an **Open-limit sensor with awning** follows it while its
awnings' strategy is *Awnings first* or *Awnings by hand*, and the plain
open-limit sensor otherwise (also while the one with awning is unknown).
Behind two awnings with different strategies, the one that shades more
counts: *Both*, then *Blinds only*.

While one of its awnings (**Shaded by**) is moving or has a command
waiting, the blind holds its lift; once the awning has stopped, it
follows the open limit at once. So with *Awnings first* the awning goes
out before the blind would come down, and when the awning comes in for
wind, the blind follows straight away.

## Recipes for awnings

**Configure > Rule list > Add a row from a recipe**. Both have the blind
condition *Is an awning*, so the blinds don't follow them.

| Recipe | When | → |
|---|---|---|
| Awning not needed: in | sun_exposure's *Clear-sky awning needed* off | in |
| Frost: awning in | outdoor temperature below 2 °C | in (wet fabric freezes in the cassette) |

*Awning not needed* is for an awning with a fixed shade position; one
that follows the extension comes in by itself.
