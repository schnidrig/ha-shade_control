# Something's wrong

Common symptoms, and where to look. For any blind, start with its
**Decisions** page on the [dashboard](dashboard.md#decisions): it shows
which row decided, every row's state, the last command, and a log of what
happened. Without the dashboard, the same is in the attributes of
`sensor.<blind>_target` ([Why did my blind do
that?](rules.md#why-did-my-blind-do-that)).

To try something out without waiting for the sun or the night, use
[test mode](testing.md).

## Nothing moves at all

- **The master switch is off.** A new installation starts with it off:
  Shade Control only shows what it would do, and the targets on the
  dashboard are dashed. Turn on *Automation* at the top of the dashboard
  ([Master switch](wind-and-season.md#master-switch)).
- **The blind is on `manual`.** Its mode buttons show it. Set it to
  *Auto*.
- **The target is *Hold (send nothing)*.** A row decided to leave the
  blind alone, for example *Manual override* or *Night, someone home*.
  The card names the row.
- **The cover is unavailable.** The command is sent when it's back.

## A blind won't follow the sun any more

- **A manual override.** Someone moved it by hand, and Shade Control
  leaves it alone until the target changes. The card says who moved it
  and from where to where; *End* gives it back to the rules
  ([Manual override](manual-override.md)).
- **Kept until raised by hand.** A row such as *Down at dawn: keep until
  raised* holds the blind until someone raises it. Raise it by at least
  15 %, or set a mode ([Keep until raised by
  hand](rules.md#keep-until-raised-by-hand)).
- **The sun sensor is unknown.** Then the blind holds. Check the sensor
  on the blind's Decisions page.
- **A mode other than *Auto*.** `open`, `closed` and `shade` win over the
  sun rows.

## A blind opened in the middle of the night

The default list has no night rows: when nothing else applies,
*Otherwise open* does, at night too. It matters after a re-send, when the
master switch is turned on, or when a manual override ends. Add the night
[recipes](rules.md#recipes), or let an automation set the modes at
bedtime ([Example: good night, good morning](example-good-night.md)).

## A blind I moved by hand doesn't stay there

- **The target changed soon after.** A manual override lasts until the
  target changes, by default: move a blind at 10:14, and when the sun
  comes at 10:15 it shades. The blind's log shows both. To keep it longer,
  choose an override for some minutes or until a time of day ([When it
  ends](manual-override.md#when-it-ends)).
- **The move was too small.** A move starts an override only from 15 %
  position or 50 % tilt ([Minimum
  move](manual-override.md#minimum-move)). Without one, the blind moves
  again at the next target change.
- ***Manual moves: Ignore them*** is set for the blind or on the
  controller: no move by hand starts an override.
- **A position limit.** A blind moved below its lowest or above its
  highest position is sent back at once ([Position
  limits](shade-actions.md#position-limits)).
- **Wind or rain protection** is on.
- **An old automation** still moves the blind. Turn off the automations
  that Shade Control replaces ([Migrating](migrating.md)).

## Shade Control doesn't notice my remote

Many one-way radio motors don't tell Home Assistant when someone uses the
remote or a wall switch. Then Shade Control can't see the move: no
manual override starts, and a row kept until raised by hand stays until
its time limit. Use the dashboard, the paced cover or a voice command
instead, as they count as moves by hand. Or give the blind *Manual
moves: Ignore them*, if its state in Home Assistant is only a guess
([What counts as manual](manual-override.md#what-counts-as-manual)).

## Some blinds miss a command when many move at once

Some blind controllers lose commands that come too quickly. Raise the
**gap between commands** on the controller ([Pacing](shade-actions.md#pacing)).
Move several blinds through their paced covers or the group covers, not
the original covers, so they get the gap too ([Paced
covers](paced-covers.md)). *Re-send all* sends every target again.

## The blinds go up and down with every cloud

The **open delay** (default 15 min) keeps a blind down for a while after
the sun goes. Raise it, or give the blind an *Open delay only while …*
sensor: with sun_exposure's *Clear-sky sun*, clouds wait the delay, but
the blind opens at once when the sun has moved past the window ([With
sun_exposure](sun-exposure.md)).

## The blinds don't shade, although the sun shines in

- **Outside the shading season.** Below 16 °C (24 h mean) the sun is let
  in, to warm the house. The dashboard's Decisions page shows the season
  and its sensor ([Shading season](wind-and-season.md#shading-season)),
  and whether the season is [set by
  hand](wind-and-season.md#setting-the-season-by-hand) to *No shading*.
  A blind with *Ignore shading season* shades all year.
- **The sun sensor is off.** Check it on the blind's Decisions page: with
  sun_exposure, *Sunshine* is off under clouds and when something in
  front of the window blocks the sun.
- **The shade delay** is still running.

## The blinds close fully instead of tilting the slats

That's *Heat: close fully*, in the hot season: where the sun shines in,
keeping the heat out comes before daylight ([Hot
season](wind-and-season.md#hot-season)). Raise the hot season's
threshold, set the [season by
hand](wind-and-season.md#setting-the-season-by-hand) to *Shading*, or add
the recipe *Heat, someone home* to shade with the slats while people are
home.

## Sun gets through the slats, or they close too far

The slats follow the sun with *Lift and tilt* and *Block the sun*, which
needs a profile angle sensor (sun_exposure's *Profile angle*). Without
one, the slats don't follow the sun. If they follow it but let sun
through or close too far, check the slat width and spacing, the tilt
calibration and the safety margin ([Tilt that blocks the
sun](shade-actions.md#tilt-that-blocks-the-sun)).

## The awning doesn't go out

- **Wind or rain protection** is on, or was until the hold time ended
  (default 10 min for wind, 30 min for rain).
- **Outside the shading season**, or the sun sensor is off: awnings go
  out only for `shade`.
- **Its mode** is *In* or *By hand*.
- **Nobody is home**: the default row *Nobody home: awnings in*.

## My cover has a new ID: `cover.…_raw`

That's the [paced cover](paced-covers.md#hide-the-original-cover): it
took the cover's ID, because *Hide the original cover* is ticked, and the
original became `…_raw`, hidden. Your dashboards and automations keep
working; voice aliases, labels, icon and voice exposure moved to the paced
cover. To have the original back as it was, untick *Hide the original
cover* in the blind's settings.

## A row never applies

- **An error on the card.** A condition that isn't valid never matches;
  the blind card and the Decisions page show it.
- **A calendar row.** A calendar's `message` attribute names the next
  event even while none is running: check `state: "on"` too
  ([Calendars](rules.md#calendars)).
- **A row above it wins.** On the Decisions page, the rows below the
  winning one say *not checked*.

## The dashboard looks old after an update

Restart Home Assistant after an update, then reload the page in the
browser. The dashboard's files are loaded with a version taken when Home
Assistant starts.
