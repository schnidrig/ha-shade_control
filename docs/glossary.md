# Words used here

The words these docs and Shade Control's settings use, in alphabetical
order, each with where to read more.

## Automation

The [master switch](#master-switch)'s name on the dashboard.

## Awning

A cover that reaches out from the wall. It goes *out* only for the
target [shade](#target); *open* and *closed* both pull it *in*. Its mode
buttons say *By hand*, *In*, *Out* and *Auto* ([Shade
actions](shade-actions.md#shade-actions), [Awnings](awnings.md#the-awnings-modes)).

## Blind

A cover Shade Control looks after, with its own settings, [rule
list](#rule-list) and entities: mode, target, override, re-send buttons
and a [paced cover](#paced-cover). An awning is a blind too, in the
settings.

## Blind condition

A fact checked for each blind on its own sensors, so one [row](#row)
works for every blind: *Sun sensor on*, *In shading season*, *Window
open*, *Occupied* and so on ([Conditions](rules.md#conditions)).

## Block the sun

Slats tilted just enough to keep direct sun out, and following the sun
as it moves. It needs a [profile angle](#profile-angle) sensor ([Tilt
that blocks the sun](shade-actions.md#tilt-that-blocks-the-sun)).

## Clear-sky sun, Sunshine

Two of sun_exposure's sensors for a window. *Clear-sky sun* is on while
the sun would shine in under a clear sky, *Sunshine* while it actually
does ([With sun_exposure](sun-exposure.md)).

## Condition

What must be true for a [row](#row) to apply: its blind conditions, its
modes and Home Assistant's own conditions, all together
([Conditions](rules.md#conditions)).

## Controller

Shade Control's settings for the whole house, under **Settings > Devices
& services > Shade Control > Configure**: the [rule list](#rule-list),
the defaults for every blind, and the house-wide sensors. Not a device
you have to buy.

## Controller default

A setting a blind takes from the controller until you give it its own
value ([Controller defaults](shade-actions.md#controller-defaults)).

## Decisions page

The dashboard page that shows, per blind, why it has its target: every
row and its state, its day and its log
([Dashboard](dashboard.md#decisions)).

## Dry after rain

An awning's setting: taken in wet by rain protection, it goes out for a
while once rain and wind have stopped ([Awnings](awnings.md#dry-after-rain)).

## Follow the extension sensor

An awning's shade action: as far out as its extension sensor says,
rounded up ([Awnings](awnings.md#follow-the-extension)).

## Furthest out, least out

An awning's position limits ([Awnings](awnings.md#settings-of-an-awning)).

## Gap between commands

How long Shade Control waits between two commands, because some blind
controllers lose commands that come too quickly
([Pacing](shade-actions.md#pacing)).

## Group cover

One cover for several blinds: all blinds, all awnings, a floor or a
facade ([Group covers](paced-covers.md#group-covers)).

## Hold (send nothing)

The [target](#target) that leaves the blind where it is.

## Hot season

Hot weather, from a temperature sensor such as the 24 h mean outdoor
temperature (from 20 °C by default), or an on/off entity of your own.
The default list then closes blinds fully where the sun shines in ([Hot
season](wind-and-season.md#hot-season)).

## Ignore the awning

A switch of a blind behind an awning, and an option of a row's own shade
action: the lift follows the open limit without the awning, as if it
weren't out ([Awnings](awnings.md#blinds-behind-an-awning)).

## Keep, keep after

A row goes on applying for a while after its condition has ended
([Timing](rules.md#timing)).

## Keep until raised by hand

A row goes on applying after its condition has ended, until someone
raises the blind. Also called the *latch* in the internals ([Keep until
raised by hand](rules.md#keep-until-raised-by-hand)).

## Manual moves

The setting that says what a [move by hand](#move-by-hand) does: a
[manual override](#manual-override) until the target changes (default),
for some minutes or until a time of day, or *Ignore them* ([When it
ends](manual-override.md#when-it-ends)).

## Manual override

After a move by hand, Shade Control leaves the blind alone for a while;
only wind and rain protection and the position limits still move it
([Manual override](manual-override.md)).

## Master switch

Turns the whole automation on and off. Off, Shade Control only shows
what it would do: a [simulation](#simulation). A new installation starts
with it off ([Master switch](wind-and-season.md#master-switch)).

## Minimum move

How far a blind must be moved by hand to count: 15 % position or 50 %
tilt, by default ([Minimum move](manual-override.md#minimum-move)).

## Mode

What you want from a blind: *Auto* (the rules decide), *Open*, *Closed*,
*Shade* (that, whatever the sensors say) or *Manual* (Shade Control
leaves it alone) ([Changing modes](modes.md)).

## Move by hand

Any move Shade Control didn't make: a remote, a wall switch, the
dashboard, a voice command, another automation, or a command through the
paced cover ([What counts as
manual](manual-override.md#what-counts-as-manual)).

## Only while …

Makes a setting apply only while an entity is on. *Open delay only while
…* uses the open delay only while, say, sun_exposure's *Clear-sky sun*
is on ([With sun_exposure](sun-exposure.md)).

## Open delay, shade delay

How long a blind waits before it opens after the sun has gone (default
15 min), or before it shades after the sun has come (default 0). Used by
the default sun and heat rows.

## Open limit

How far a blind may stay open so that the sun reaches no further into
the room than you allow; sun_exposure's *Clear-sky open limit* ([Lift
that follows the open
limit](shade-actions.md#lift-that-follows-the-open-limit)).

## Open limit with awning

A blind behind an awning: sun_exposure's open limit with the awning where
it is now, followed unless the blind [ignores the
awning](#ignore-the-awning) or the awning is going in ([Awnings](awnings.md#blinds-behind-an-awning)).

## Original cover

The cover from your blind's own integration. With *Hide the original
cover* (off by default), it becomes `cover.…_raw`, hidden, and the paced
cover takes its ID and its voice and label settings ([Hide the original cover](paced-covers.md#hide-the-original-cover)).

## Paced cover

A cover Shade Control makes for each blind. It shows the blind's state
and sends its commands through the [send queue](#send-queue), with the
gap between them. Use it wherever you used the original ([Paced
covers](paced-covers.md)).

## Position limits

A lowest and a highest position for a blind, which Shade Control never
goes past, for example to keep a cat flap clear ([Position
limits](shade-actions.md#position-limits)).

## Profile angle

How high the sun appears seen from the side of the window; what the
slats need to block it. From sun_exposure's *Profile angle* ([Tilt that
blocks the sun](shade-actions.md#tilt-that-blocks-the-sun)).

## Protected

The [target](#target) during wind or rain protection: blinds open,
awnings in.

## Protect from rain

A blind setting: rain protection acts on this blind. On for awnings, off
for blinds ([Rain protection](wind-and-season.md#rain-protection)).

## Rain protection, wind protection

While a rain or wind sensor is on, and for a hold time after, blinds
open and awnings come in, in every mode. Rain protection acts only on
blinds with *Protect from rain* ([Wind
protection](wind-and-season.md#wind-protection)).

## Recipe

A ready-made [row](#row) to add to the rule list and adapt: the night,
the morning, a calendar, glare ([Recipes](rules.md#recipes)).

## Re-send

Send a blind's target again, for a blind that missed a command.
Selecting a mode always re-sends too ([Re-send](modes.md#re-send)).

## Row

One line of the [rule list](#rule-list): a condition and a
[target](#target), and optionally a wait and a keep. Reads like a
sentence: *When* ‹condition› *→* ‹target› ([The rule list](rules.md)).

## Rule list

The ordered list of rows that decides each blind's target. Checked from
the top; the first row whose condition is true wins ([The rule
list](rules.md)).

## Rules of this blind

A blind's own differences from the controller's rule list: rows changed,
added or left out ([Per-blind
differences](rules.md#per-blind-differences)).

## Season

The select that sets the shading and hot seasons by hand: *No shading*,
*Shading* or *Heat*, or *Automatic* for the sensors ([Setting the season by
hand](wind-and-season.md#setting-the-season-by-hand)).

## Send queue

The one line all of Shade Control's commands go through, one after
another, with the gap between them.

## Shade action

What *shade* does with a blind: close (the default), its favourite
position, a position, or *Lift and tilt* ([Shade
actions](shade-actions.md#shade-actions)).

## Shaded by

The awnings in front of a blind's window: it holds while one moves, and
doesn't count one that is going in ([Awnings](awnings.md#blinds-behind-an-awning)).

## Shading season

The part of the year when the blinds shade, from a temperature sensor
such as the 24 h mean outdoor temperature (from 16 °C by default), or an
on/off entity of your own. Without a sensor, it's always shading season.
Outside it, the sun is let in to warm the house ([Shading
season](wind-and-season.md#shading-season)).

## Simulation

Rules run, nothing is sent. The targets show *(simulation)* and are
dashed on the dashboard. The master switch off makes one; so does a row
with the target *simulation* ([Targets](rules.md#targets)).

## Sun sensor

The on/off entity that tells a blind whether the sun shines on its
window, such as sun_exposure's *Sunshine*.

## Target

What the rules want for a blind now: *Open*, *Closed*, *Shade*,
*Protected* or *Hold (send nothing)* ([Targets](rules.md#targets)).

## Test mode

Set a blind's inputs by hand and see what it would do, without waiting
for the sun or the night ([Test mode](testing.md)).

## Tilt steps

For slats that turn by whole motor steps: the number of steps from open
to closed ([Slats in steps](shade-actions.md#slats-in-steps)).

## Trace

The list of every row's state for a blind, in its target sensor's
attributes and on the Decisions page ([Why did my blind do
that?](rules.md#why-did-my-blind-do-that)).

## Valance

The vertical screen at an awning's front bar. A motorised one follows its
own sensor ([Awnings](awnings.md#motorised-valance)).

## Wait, wait before

A row's condition must be true for a while before the row applies
([Timing](rules.md#timing)).
