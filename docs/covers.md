# Which covers work

Shade Control works with any cover entity in Home Assistant: venetian
blinds with slats, roller shutters, roller blinds, curtains and awnings.
It doesn't talk to the motors itself; it sends the cover's ordinary
commands (`open_cover`, `set_cover_position` and so on). What a blind
can do depends on which of them its cover offers.

## What each cover feature gives

| The cover can | Then you get |
|---|---|
| Open and close | *Open*, *Closed*, and *Shade* as *Close* |
| Stop | *Shade* as *Favourite position* |
| Go to a position | *Shade* as a position, a lift that [follows the open limit](shade-actions.md#lift-that-follows-the-open-limit), [position limits](shade-actions.md#position-limits) |
| Go to a tilt position | *Lift and tilt*, [tilt that blocks the sun](shade-actions.md#tilt-that-blocks-the-sun), [slats in steps](shade-actions.md#slats-in-steps) |

To see what yours offers, open the cover's more-info dialog: a position
slider means it can go to a position, a tilt slider that it can tilt.

- **Open and close only:** a shade action that needs a position closes
  the blind instead, and says so in the log. A move by hand counts when
  the cover ends up open after closed, or the other way round.
- **No tilt:** a blind's form offers *Lift and tilt* only for a cover
  that can tilt. A blind that takes *Lift and tilt* from the controller
  gets only the lift.
- The blind's form also refuses position limits for a cover that can't
  go to a position, and tilt steps for one that can't tilt.

## The favourite position

*Favourite position* sends `stop_cover` while the blind stands still.
Many radio motors then go to the position stored in the motor. If yours
doesn't, the command does nothing: pick *Position* or *Lift and tilt*
instead. While a lowest position is set, the lowest position is sent
instead, because nobody can check where the favourite one is.

## Awnings

Set the blind's kind to *Awning*. Shade Control expects what Home
Assistant expects of an awning: *open* means out, *closed* means in. So
`open` and `closed` both send `close_cover` (in), and only `shade` sends
the awning out. Position limits are for blinds only; an awning has
*Furthest out* and *Least out* instead ([Awnings](awnings.md)).

## Covers that don't report back

Some covers, often on one-way radio, can't tell Home Assistant where the
blind is. Their state is a guess: the last command, or a position worked
out from the run time.

- **Missed commands:** if a blind sometimes doesn't move, Shade Control
  can't see it. [Re-send](modes.md#re-send) sends its target again, as
  does selecting a mode. If many blinds move at once and some miss it,
  make the [gap between commands](shade-actions.md#pacing) longer.
- **Remotes and wall switches:** a press that the cover can't report
  isn't seen, so it starts no [manual override](manual-override.md). The
  blind is sent its target again at the next change. A move through Home
  Assistant (the dashboard, voice, the paced cover) is always seen.
- **Position limits** send a blind back only if the cover reports the
  move.

> [!TIP]
> Many popular Somfy blinds use RTS, a one-way radio: the motors don't
> report back. [ESPSomfy-RTS](https://github.com/xkain/ESPSomfy-RTS)
> helps with these. It is a gateway on an ESP32 with a 433 MHz radio
> module that sends the commands, works out each blind's position and
> tilt from its run time, and listens to your remotes, so their presses
> reach Home Assistant too. In Home Assistant, use its integration
> [ESPSomfy-RTS
> Enhanced](https://github.com/xkain/ESPSomfy-RTS-enhanced).

## Covers that report late

Some controllers report the blind's position on their own timer while it
moves, without saying who moved it. Changes like that, within the
**travel time** after Shade Control's own command and heading where that
command sends the blind, count as Shade Control's own, not as a move by
hand. The default is 120 s, under *Manual override* in the controller's
settings (and in each blind's). If your blinds take longer to run, or a
blind's own moves start a manual override, make it longer.

## Hiding the original cover

[Hide the original cover](paced-covers.md#hide-the-original-cover)
renames the original to `…_raw`, so it needs a unique ID (an entity you
can rename in the UI). Most integrations give one; a cover from YAML
without `unique_id` doesn't have one. The form says so, and the blind
then works with the original shown.

## One blind, one cover

Each blind is one cover, the motor's own. For several blinds at once,
use Shade Control's [group covers](paced-covers.md#group-covers) rather
than a cover group: those pass every command on paced, and each blind
keeps its own rules. A paced cover of Shade Control can't be picked as a
blind's cover; pick the original.
