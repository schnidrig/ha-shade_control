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
   extension sensor from sun_exposure, and the awning's *Sunshine* as its
   sun sensor (on while the awning is needed and the sun shines; give the
   awning a *Sunshine sensor* in sun_exposure). Set the shade action to
   **Follow the extension sensor**.
3. Edit the blinds behind it. In *Lift that follows the open limit* they
   get the **Open-limit sensor with awning** and **Shaded by**, also
   filled in from sun_exposure.
4. Leave the awning on *Auto*, or choose its [mode](#the-awnings-modes).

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

### Why the awning isn't where the sensor says

The sensor is the ideal position, from geometry alone. The awning also
follows your rules, the weather and your hand, and it moves only now and
then. So the two can differ, also while the sun shines:

| The awning is | Why |
|---|---|
| a few % further out | The position is rounded up to the step: slightly too far out still shades. |
| further out for a while | Less shade is needed now, but it comes in only by a whole step, and at most every *Move at most every*. |
| less far out for a short time | It is still moving, or waits until it may move again. |
| in | Wind or rain protection, nobody home, outside the shading season, or the mode *In*. Or its sun sensor is off: a cloud, or the awning would shade only a sliver. Or the sun has only just come out, and the shade delay is running. |
| fully out | The heat row, or [drying after rain](#dry-after-rain). |
| at another fixed position | The shade action isn't *Follow the extension sensor*, or the sensor was unknown when the awning went out. |
| never beyond, or never below, some position | *Furthest out* or *Least out*, see [below](#settings-of-an-awning). |
| anywhere | You moved it by hand, its mode is *By hand*, or the master switch is off. |

The dashboard's [*Decisions* page](dashboard.md#decisions) shows which row
decided.

If Home Assistant shows the right position but the awning itself is
somewhere else, the cause is the motor: many report no position, so it is
only worked out from the travel times. A missed radio command or inexact
times make it wrong. Moving the awning fully in or out usually sets it
right.

## Settings of an awning

In the awning's settings, section *Awning*:

| Setting | |
|---|---|
| **Extension sensor** | What *Follow the extension sensor* follows. |
| **Furthest out** | Never further out (a pergola, plants), also when moved by hand: a move beyond it is sent back. |
| **Least out** | While shading, at least this far out. |
| **Valance cover**, **Valance sensor** | A [motorised valance](#motorised-valance). |
| **Dry after rain** | Minutes out to [dry after rain](#dry-after-rain). Empty: off. |

Wind and rain protection always bring the awning in, whatever the limits.

## Motorised valance

A valance with its own motor follows its sensor (sun_exposure's
*Clear-sky valance*, in % down) while the awning follows the extension.
Its cover counts like an awning's: 0 % is up (in), 100 % fully down.
For everything else (in, wind, rain, another shade action) it comes up,
before the awning comes in.

With low sun from the side, sun_exposure may ask for the valance alone
(extension 0, valance down): further out, the sun would get past its end.
The awning then stays in with the valance down, and the blinds behind it
count its shade.

The awning's card on the [dashboard](dashboard.md) has a row for the
valance: how far down it is, with up, stop and down (tap the drawing for
its slider). A valance moved by hand stays where it is until its sensor
asks for another position, or the awning comes in.

<p align="center"><img src="awning-valance.png" width="400" alt="The card of the Patio Awning on a December afternoon: target Out from row 15 &quot;Sun: shade&quot;, sun now, until 15:45. A bar of today with the sun from early afternoon. The awning is drawn 20 % out, with Retract, Stop and Extend. Below it the valance's row: Valance down, with buttons up, stop and down. The mode is on Auto."></p>

<p align="center"><em>Low sun from the side: the awning is only 20 % out, with its valance fully
down.</em></p>

## Dry after rain

Fabric rolled up wet gets mildew. With **Dry after rain** set, an awning
that rain protection took in while it was out is wet. Once rain
protection has ended (after its hold time, so it has been dry for a
while) and there is no wind, it goes fully out for the minutes set, then
back to its target. Rain again starts over; an awning that was in when
the rain came stays dry.

![The timeline and the log of the Terrace Awning at 13:45 on a hot day with passing clouds. In the lanes of today, the target is Out from about 09:50, with short breaks, then Protected from 12:00 and Out again from 13:30; the position follows: out, in from 12:00, out from 13:30. The log, newest first: 13:30 target Out from row 9 "Dry after rain", sent; 12:00 target "Protected: in" from row 2 "Rain protection", sent.](awning-dry-after-rain.png)

*Rain at 12:00 brings the awning in, wet. At 13:30, half an hour after the
rain has stopped, rain protection ends and the awning goes out to dry.
(This list has rows of its own, so "Dry after rain" is row 9 here.)*

It works through row 7 of the [default list](rules.md#the-default-list),
*Dry after rain* (blind condition *Drying after rain*), below the modes:
a mode set by hand, the master switch off and a manual override come
first. Wind protection is above it and still wins.

## The awning's modes

An awning has the [modes](modes.md) of every blind, labelled for an
awning (`select.<awning>_mode`):

| Mode | Awning |
|---|---|
| **By hand** (`manual`) | Shade Control doesn't move it |
| **In** (`closed`) | stays in |
| **Out** (`shade`) | goes out (its shade action) |
| **Auto** (default) | the [rule list](#auto-the-rows-for-awnings) decides |

The blinds behind it take it into account wherever it is, also when you
move it by hand ([Blinds behind an awning](#blinds-behind-an-awning)).

### Auto: the rows for awnings

On *Auto*, the [default list](rules.md#the-default-list) decides as for
every blind, with these rows for awnings:

| # | Row | Awning |
|---|---|---|
| 7 | Dry after rain | out to [dry](#dry-after-rain) |
| 8 | Heat: close fully (sun in hot season) | fully out |
| 9 | Nobody home: awnings in (awnings only) | in |
| 10 | Sun: shade | out (its shade action) |
| 11 | Otherwise open | in |

Like every row, they can be changed, moved or deleted. A rule list
edited before rows 7 and 9 existed doesn't have them. Add them yourself:

| Row | Blind conditions | Target | Where |
|---|---|---|---|
| 7: Dry after rain | *Drying after rain* | Shade, with its own shade action *Fully out* | below the modes, above the heat row |
| 9: Nobody home: awnings in | *Is an awning* and *Not occupied* | Open (an awning goes in) | below the heat row, above the sun row |

## Blinds behind an awning

A blind with an **Open-limit sensor with awning** follows it: it stays
open longer while the awning shades its window, wherever the awning is,
whether Shade Control or you moved it.

A narrow strip of sun, through the gap between two awnings for example,
would bring the blind down anyway. sun_exposure's
[*Sun allowed on the glass*](https://github.com/schnidrig/ha-sun_exposure/blob/main/docs/awnings.md#a-window-under-an-awning)
on the window lets such a strip be.

It follows the plain open-limit sensor instead (shades as if there were
no awning):

- while its switch **Ignore the awning** is on
  (`switch.<blind>_ignore_awning`, kept across restarts), for example in
  great heat;
- while the winning row's own shade action has **Ignore the awning** on;
- while one of its awnings (**Shaded by**) is in or going in, so it
  doesn't wait for it;
- while the open limit with awning is unknown.

The switch is an ordinary switch, so a script can turn it on for several
blinds at once:

```yaml
action: switch.turn_on
target:
  entity_id:
    - switch.living_room_ignore_awning
    - switch.kitchen_ignore_awning
```

While one of its awnings is moving or has a command waiting that will move
it, the blind holds its lift; once the awning has stopped, it follows the open limit at
once. So the awning goes out before the blind would come down, and when
the awning comes in (wind, nobody home), the blind follows straight away.

The [blind card](dashboard.md#the-blind-card) of a blind behind an
awning has *Ignore the awning* as a button below its modes. The card of
an awning that sun_exposure describes (one that follows its *Clear-sky
extension*, or whose cover a sun_exposure awning names, such as one with
a fixed shade position) shows no window's view (sun_exposure's awning card below it shows the awning), and
its sun line and bar of today, and the clear-sky sun lane on its
*Decisions* page, count the clear-sky sun on any of the windows and areas
the awning shades.

## Recipes for awnings

**Configure > Rule list > Add a row from a recipe**. Both have the blind
condition *Is an awning*, so the blinds don't follow them.

| Recipe | When | → |
|---|---|---|
| Awning not needed: in | sun_exposure's *Clear-sky awning needed* off | in |
| Frost: awning in | outdoor temperature below 2 °C | in (wet fabric freezes in the cassette) |

*Awning not needed* is for an awning with a fixed shade position; one
that follows the extension comes in by itself once the sun is off its
windows and areas. It also helps one that follows the extension: sun_exposure
turns *Needed* off when the awning, fully out, would shade only a sliver
(low winter sun from the side, under the awning), while the extension still
says 100. With the recipe, the awning stays in then. How big a sliver is
the awning's setting *Least shade worth extending* in sun_exposure.
