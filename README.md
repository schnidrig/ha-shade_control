# Shade Control for Home Assistant

Blinds that do the right thing and then stay out of the way. Shade Control
moves your blinds and awnings from a short list of rules: shade while the
sun shines in, close fully in hot weather, pull everything in when the
wind gets up, and otherwise leave the room bright. When someone moves a
blind by hand, it notices and leaves that blind alone for a while.

It doesn't tell you how your blinds should work: you stay in control and
say how. Every rule can be changed, and you decide what matters most,
how much is automated and what is left to people. Shade Control carries
it out.

You don't start from nothing, though: it works out of the box. Only
your covers are required; every sensor and setting is optional, with a
sensible default ([what you can leave out](#what-you-can-leave-out)).
Add your covers, and the default rules shade where the sun shines in,
protect from wind and rain, and keep the blinds open the rest of the
time. Add
rows when the house needs more: closed at night when nobody is home,
dark bedrooms at dawn, the TV free of glare
([Getting started](#getting-started)).

![The Blinds page of the dashboard on a sunny morning, before the hot season. At the top: Automation on, wind and rain protection off, the shading season on, the hot season off, and Re-send all. Below, the ground floor's first three blind cards, each with the sun now, the view out of the window with today's sun path, a bar of today, the blind, its slats and its mode on Auto. Kitchen and Living Room: target Shade from row 15 "Sun: shade", the blinds down with the slats at 40 %, "set by the rules: just enough to block the sun". Below their modes a button, Ignore the awning, as both are behind an awning. Office: target "Hold (send nothing)" from row 5 "Manual override", the blind 30 % open, and a note: moved by hand (switch or remote) from 0 to 30 % open, manual override until the target changes, with a button to end it.](docs/dashboard-blinds.png)

*A sunny morning: the Kitchen and the Living Room are down, their slats
tilted just enough to keep the sun out. In the Office someone set the
blind by hand, so Shade Control leaves it alone until its target changes,
when the sun has left the window.*

## A list of rules, read from the top

Each blind has a rule list. Shade Control reads it from the top, and the
first row whose condition is true sets the target; the rows below are
ignored. This is the list every blind starts with:

| # | When | Then |
|---|---|---|
| 1 | Wind protection on | protected |
| 2 | Rain protection on (awnings) | protected |
| 3 | Master switch off | only show what it would do |
| 4 | Someone moved the blind by hand | hold |
| 5 | Mode is manual | hold |
| 6 | Mode is open, closed or shade | that |
| | *your rows go here* | |
| 7 | **Heat**: sun on the window, in the hot season | close fully |
| 8 | **Sun**: sun on the window, in the shading season | shade |
| 9 | Otherwise | open |

Because the first true row wins, the order says what matters most: wind
protection beats everything, a mode set on the dashboard beats your own
rows, and the sun rows only decide when nothing above them does.

Every row can be changed, moved or deleted, on all blinds at once or on
one blind only. You add rows from any entity or Home Assistant condition,
or from a recipe: night with nobody home, the morning until the wake-up
time, a calendar event, an open door, night cooling, glare on the TV.
More in [The rule list](docs/rules.md).

## Shade, but keep the daylight

Shading doesn't have to mean dark. With slatted blinds, Shade Control can
tilt the slats just enough to keep the direct sun out, and leave the gaps
between them open for daylight and the view. As the sun moves, the slats
follow. A blind without slats can come down just far enough instead, so
the sun reaches no further into the room than you allow.

Both need a sensor that knows the sun's angle at the window.
[sun_exposure](https://github.com/schnidrig/ha-sun_exposure) gives one for
each window; Shade Control picks it up by itself
([With sun_exposure](docs/sun-exposure.md)). Only in hot weather do the
blinds close fully where the sun shines in.

## Hands stay in charge

An automation that undoes what you just did is worse than none. When
someone moves a blind by hand, with a remote, a wall switch, the dashboard
or a voice command, Shade Control counts it as a **manual override**: it
leaves that blind alone until the target changes, or for as long as you
choose. Only wind and rain protection still move it. A small nudge
doesn't count, and a remote's wheel that stops off the mark and the
correction after it count as one move.

Some rows go further: *keep until raised by hand*. A blind lowered at
night stays down in the morning until someone raises it, so sleeping in
needs nothing. More in [Manual override](docs/manual-override.md).

## Commands that arrive

Some blind controllers lose commands that come too quickly, and one-way
radio motors never say whether a command arrived. Shade Control sends its
commands one after another, with a gap between them, and works with any
cover. Each blind gets a **paced cover** that sends through the same
queue, so a dashboard button, a group or a voice command for the whole
house doesn't swamp the controller either
([Paced covers](docs/paced-covers.md)).

## Why did my blind do that?

Every blind says what it wants and why: its target sensor names the rule
row that decided, and the dashboard's **Decisions** page shows every row
and its state, the day as a timeline, and a log of what changed, the
commands sent and each move by hand. To check your rules before you rely
on them, [test mode](docs/testing.md) lets you set a blind's inputs by
hand and shows what it would do.

![The Decisions page of the Office: "Office: why Hold (send nothing)?", with buttons for the controller's rules, the blind's rules and Re-send. A table of the 16 rule rows, each with its condition, its target and its state: rows 1 to 4, wind protection, rain protection, frost and master switch off, inactive; row 5, Manual override, active and marked; the rows below it not checked. Under the table: the reason, the last command (shade, tilt to block the sun, at 10:22), the slats at 40 %, the profile angle 21.5° and the sensors the blind looks at. Below, today as lanes: the target, hold until 08:15, then open, from 10:22 shade for a moment, then hold again; the sunshine and the clear-sky sun from 10:22, the clear sky ahead hatched until 13:31; and the position, with marks for the two moves by hand at 08:15 and 10:35.](docs/dashboard-decisions.png)

*The Office's Decisions page: row 5, the manual override, decides, and the
rows below it aren't checked. The lanes show the day so far, with a mark
for each move by hand.*

![The timeline and the log of the Living Room on a hot day, at 23:00. The lanes of today: the target, hold until the morning, open, shade from 08:53 to 16:11, open again, and shade from 17:14; the sunshine, with two short gaps, and the clear-sky sun from 08:36 to 16:11; and the position, with a mark for a move by hand at 07:00. The log, newest first: 17:14 target Shade from row 7 "Night, nobody home, hot season", sent; 16:11 target Open from row 13 "Otherwise open", sent; 08:53 target Shade from row 11 "Heat: close fully", sent; 08:36 target Hold from the same row, no command; 07:35 target Open from row 13, sent; 07:00 moved by hand (dashboard or app) from 0 to 100 % open, held anyway: no manual override needed.](docs/dashboard-day-log.png)

*A whole hot day in the Living Room: raised by hand in the morning, closed
while the sun shone in, open again, and lowered for the night with nobody
home. The log names the row behind each target.*

## What you get

For each blind, one device with:

- **Mode** select: `auto` (the rules decide), `open`, `closed`, `shade`
  (that position, whatever the sensors say) or `manual` (Shade Control
  leaves it alone). An awning's are labelled *By hand*, *In* and *Out*.
- **Target** sensor: what the rules ask for, and why.
- **Override** binary sensor: on while a move by hand holds the blind.
- **Re-send** and **End override** buttons.
- A **paced cover**: the cover, with a gap between commands. Use it in
  groups and dashboards.
- Behind an [awning](docs/awnings.md#blinds-behind-an-awning) only: the
  **Ignore the awning** switch.

For the whole house:

- The **master switch**: off, Shade Control only shows what it would do.
- **Season**: automatic, or set by hand to no shading, shading or heat.
- **Shading season**, **hot season**, **wind protection** and **rain
  protection** binary sensors.
- **Re-send all**, and **group covers** for all blinds, all awnings, each
  floor and each facade.
- The actions `shade_control.set_mode` and `shade_control.resend`, for
  blinds by entity, device, area, floor or label
  ([Changing modes](docs/modes.md)).

`<blind>` in an entity id is the cover's: `cover.living_room` gives
`select.living_room_mode` and `sensor.living_room_target`.

## Dashboard

A ready-made dashboard: add one under **Settings > Dashboards > Add
dashboard** and pick **Shade Control**.

- **Blinds**, for everyone in the house: the master switch, protection
  and seasons, open and close for all blinds, each floor and each facade,
  and a card per blind, like the ones above.
- **Awnings**, if you have any: the same for the awnings.
- **Decisions**: why each blind has its target, its day as a timeline and
  its log, with earlier days a tap away.

With sun_exposure installed, its pages follow: today's sun, the views out
of the windows and the sunshine detectors. The dashboard follows blinds
being added, renamed or moved, and its cards also work on your own
dashboards: *Add card*, then search for *Shade Control*.
[More about the dashboard](docs/dashboard.md).

## One job, done well

Shade Control turns modes, sensors and conditions into reliable commands
for your blinds. It doesn't work out where the sun is, whether it's
windy or who is at home: it takes those from the integrations that do
them best.

```mermaid
flowchart LR
  S["<img src='https://raw.githubusercontent.com/schnidrig/ha-sun_exposure/main/custom_components/sun_exposure/brand/icon.png' width='28' style='width:28px; height:28px; object-fit:contain'/> <span style='font-size:32px'>🌡️ 💨 👤 🌧️</span><br/><b>Sensors</b><br/>sun, wind, rain, temperature,<br/>windows, presence, calendars"]
  U["<span style='font-size:32px'>🤖 👤 📱</span><br/><b>Control</b><br/>automations, scripts, users:<br/>modes, buttons, actions"]
  L["<img src='https://raw.githubusercontent.com/schnidrig/ha-shade_control/main/custom_components/shade_control/brand/icon.png' width='56' style='width:56px; height:56px; object-fit:contain'/><br/><b>Rule logic</b><br/>shade_control:<br/>a rule list per blind"]
  A["<span style='font-size:32px'>🪟 ⛱️</span><br/><b>Actuators</b><br/>blinds and awnings<br/>(cover entities)"]
  E["<span style='font-size:32px'>🎯 ✋ 🍂 🛡️</span><br/><b>Status and monitoring</b><br/>target and why, override,<br/>season, wind and rain protection"]
  S --> L
  U --> L
  L -- commands --> A
  A -. manual moves .-> L
  L --> E
  classDef outside stroke-dasharray: 5 5
  class S,U,A outside
```

Any entity can be an input: a sun sensor, presence detection, window
contacts, a wind or rain sensor, a weather service. That keeps the rules
simple, and lets you pick the best sensor for each job.
[sun_exposure](https://github.com/schnidrig/ha-sun_exposure) is the sun
sensor it was made for: it knows the real obstacles in front of each
window, all year round.

There are two ways to use it, and you can mix them:

- **Simple rules, the rest by control.** Keep the rule list to shading
  and protection, and let your automations set the modes: when you go to
  bed, when you're on holiday, when you sleep in.
  [Example: good night, good morning](docs/example-good-night.md)
  shows a whole house set up this way.
- **Rules only.** Leave the modes on `auto` and let the rules work it all
  out, from presence, the time, dawn and dusk, and how the blinds were
  moved by hand. It takes more rows to set up, but then you can forget
  about it. Two whole houses are set up this way, with the reason for
  each row: [set and forget](docs/example-set-and-forget.md), where
  people move the blinds as they like and the rules follow them, and
  [on a schedule](docs/example-on-a-schedule.md), where a calendar and
  the weekly routine run the house.

## Installation

**From the Marketplace:** go to **Settings > Marketplace**, search for
*Shade Control*, install it, and restart Home Assistant. This button opens
it there:

[![Open Shade Control in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=schnidrig&repository=ha-shade_control&category=integration)

**Manually:** copy `custom_components/shade_control` into the
`custom_components` folder of your Home Assistant configuration, and
restart.

Requires Home Assistant 2026.12 or later. Works with any cover entity;
[which covers work](docs/covers.md) says what each kind gives.

## Getting started

Settings come in two levels: the **controller** holds the defaults and
the rule list for all blinds, and each **blind** follows them, except
where you give it its own value.

The forms have many fields. You can leave nearly all of them as they
are: see [what you can leave out](#what-you-can-leave-out).

1. [Install](#installation) the integration and restart Home Assistant.
2. Add the controller under **Settings > Devices & services > Add
   integration > Shade Control**: pick your covers, and if you have them,
   a shading season sensor, a wind sensor, a rain sensor and sensors that
   are on while someone is home.

   Your covers keep their IDs. Only if you tick *Hide the original cover*
   does each blind's paced cover take over its cover's ID
   ([more below](#paced-covers-and-the-originals-id)).
3. Check each blind with the ⚙ next to it under **Settings > Devices &
   services > Shade Control**: its sun sensor and how it shades. With sun_exposure,
   the sensors are already picked from the window: just check them.

   <img src="docs/ui-blind.png" width="400" alt="The top of a blind's settings, Edit blind: the cover Bedroom, the kind Blind, Hide the original cover, and under Sun the sun sensor Sunshine from the Bedroom window, filled in from the registries.">
4. Leave the blinds on *auto* and the default rule list as it is: it
   works. Nothing moves yet: a new installation starts with the
   **master switch** off, so Shade Control only shows what it would do.
   Wind and rain protection already act.
5. Add the [dashboard](#dashboard) and watch it for a while: each
   blind's card shows its target, dashed while it's only simulated. When
   you're happy with it, turn on the master switch (*Automation* at the
   top of the dashboard).
6. Add your own rows when you need them: **Configure > Rule list > Add a
   row from a recipe**, and check them with
   [test mode](docs/testing.md). The [examples](#which-example-is-for-you)
   show whole houses.

### What you can leave out

Only the covers are required. Everything else can stay empty, and you
can add it later, one piece at a time:

| No … | Then |
|---|---|
| sun sensor on a blind | the blind doesn't shade by itself; it still protects, follows its mode and your own rows. This is the one input worth having. |
| shading season sensor | it's always shading season |
| hot season sensor | the shading season's temperature is used; with none, it's never hot season |
| wind sensor, rain sensor | no wind or rain protection |
| presence sensors | someone always counts as home |
| window sensors | windows count as closed |
| profile angle sensor | the slats go to a fixed tilt instead of following the sun |
| numbers on the forms (delays, slat sizes, minimum moves, …) | an empty field on a blind follows the controller, and the controller's have defaults |

### Which example is for you

Each example is a whole house, with the reason for each part. Pick the
one closest to how you live, and take what you need:

| You … | Start with |
|---|---|
| want shade in the sun and protection from wind and rain, nothing more | the default rules: nothing to add |
| move the blinds by hand as you like, and want the rules to follow you | [set and forget](docs/example-set-and-forget.md) |
| live by a weekly routine and a calendar, and never want to touch a blind | [on a schedule](docs/example-on-a-schedule.md) |
| like buttons, voice and automations: good night, a film, nobody home | [good night, good morning](docs/example-good-night.md) |
| already have automations or a blueprint for your blinds | [migrating](docs/migrating.md): how they map to rows |

They mix well: the rules of one, and a good-night button from another.

### Paced covers, and the original's ID

Each blind gets a [paced cover](docs/paced-covers.md), which sends
commands one after another: `cover.living_room_wrapper`. Your own cover
stays as it is.

If you tick *Hide the original cover* (off by default, in the blind's
settings and when adding blinds), the paced cover takes the cover's ID
instead: `cover.living_room` is then the paced cover, and the original is
renamed to `cover.living_room_raw` and hidden, with its history. Its voice
aliases, labels, icon and voice assistant exposure move to the paced
cover. Dashboards, automations, voice, labels and groups then go through
the queue without changes.

- Covers that can't be renamed in the UI can't be hidden.
- Unticking it, removing the blind or removing Shade Control gives the
  cover its ID and its settings back.

## Documentation

### Setting up

- **[With sun_exposure](docs/sun-exposure.md)**: the sun sensors for each
  window
- **[Which covers work](docs/covers.md)**: what each cover feature gives,
  covers that don't report back
- **[Migrating from automations or a blueprint](docs/migrating.md)**
- **[Example: set and forget](docs/example-set-and-forget.md)**: a whole
  house,
  [what the occupants want](docs/example-set-and-forget.md#what-the-occupants-want),
  [the rule list](docs/example-set-and-forget.md#the-rule-list),
  [why each part is there](docs/example-set-and-forget.md#why-each-part-is-there)
- **[Example: on a schedule](docs/example-on-a-schedule.md)**: a whole
  house that follows a calendar and the weekly routine,
  [the calendar](docs/example-on-a-schedule.md#the-calendar),
  [the rule list](docs/example-on-a-schedule.md#the-rule-list),
  [why each part is there](docs/example-on-a-schedule.md#why-each-part-is-there)
- **[Example: good night, good morning](docs/example-good-night.md)**: the
  default rules, and automations that set the modes,
  [why automations](docs/example-good-night.md#why-automations-and-not-rows),
  [the scripts](docs/example-good-night.md#the-scripts),
  [the automations](docs/example-good-night.md#the-automations)

### How it works

- **[The rule list](docs/rules.md)**:
  [conditions](docs/rules.md#conditions),
  [targets](docs/rules.md#targets),
  [timing](docs/rules.md#timing),
  [keep until raised by hand](docs/rules.md#keep-until-raised-by-hand),
  [the default list](docs/rules.md#the-default-list),
  [recipes](docs/rules.md#recipes),
  [per-blind differences](docs/rules.md#per-blind-differences)
- **[Shade actions and commands](docs/shade-actions.md)**:
  [shade actions](docs/shade-actions.md#shade-actions),
  [pacing](docs/shade-actions.md#pacing),
  [tilt that blocks the sun](docs/shade-actions.md#tilt-that-blocks-the-sun),
  [lift that follows the open limit](docs/shade-actions.md#lift-that-follows-the-open-limit),
  [position limits](docs/shade-actions.md#position-limits)
- **[Wind, rain, seasons and master switch](docs/wind-and-season.md)**:
  [wind protection](docs/wind-and-season.md#wind-protection),
  [rain protection](docs/wind-and-season.md#rain-protection),
  [shading season](docs/wind-and-season.md#shading-season),
  [hot season](docs/wind-and-season.md#hot-season),
  [setting the season by
  hand](docs/wind-and-season.md#setting-the-season-by-hand),
  [master switch](docs/wind-and-season.md#master-switch)
- **[Manual override](docs/manual-override.md)**:
  [what counts as manual](docs/manual-override.md#what-counts-as-manual),
  [minimum move](docs/manual-override.md#minimum-move),
  [when it ends](docs/manual-override.md#when-it-ends)
- **[Changing modes](docs/modes.md)**: from a dashboard, a script or an
  automation, [the action](docs/modes.md#the-action),
  [re-send](docs/modes.md#re-send)
- **[Awnings](docs/awnings.md)** (an add-on):
  [follow the extension](docs/awnings.md#follow-the-extension),
  [motorised valance](docs/awnings.md#motorised-valance),
  [dry after rain](docs/awnings.md#dry-after-rain),
  [the awning's modes](docs/awnings.md#the-awnings-modes),
  [blinds behind an awning](docs/awnings.md#blinds-behind-an-awning)
- **[Paced covers](docs/paced-covers.md)**:
  [hide the original cover](docs/paced-covers.md#hide-the-original-cover),
  [group covers](docs/paced-covers.md#group-covers)

### Watching it

- **[Dashboard](docs/dashboard.md)**:
  [the pages](docs/dashboard.md#the-pages),
  [options](docs/dashboard.md#options),
  [cards on your own dashboards](docs/dashboard.md#cards-on-your-own-dashboards)

### When something's off

- **[Something's wrong](docs/troubleshooting.md)**: common symptoms,
  [nothing moves](docs/troubleshooting.md#nothing-moves-at-all),
  [opened at night](docs/troubleshooting.md#a-blind-opened-in-the-middle-of-the-night),
  [a move by hand doesn't stay](docs/troubleshooting.md#a-blind-i-moved-by-hand-doesnt-stay-there),
  [missed commands](docs/troubleshooting.md#some-blinds-miss-a-command-when-many-move-at-once)
- **[Why did my blind do that?](docs/rules.md#why-did-my-blind-do-that)**:
  the target sensor shows which row decided, and why
- **[Test mode](docs/testing.md)**: set a blind's inputs by hand and see
  what it would do, [simulate or execute](docs/testing.md#simulate-or-execute)

### Background

- **[Words used here](docs/glossary.md)**: every term these docs use,
  in a few words, with where to read more
- **[Internals](docs/internals.md)**: every detail behind the above, not
  needed to use it
- **[Internals: dashboard](docs/internals-dashboard.md)**: the same for
  the dashboard and its cards
- **[Development](docs/development.md)**: layout, tests
- **[Changes](docs/changelog.md)**: what changed, by date

## Awnings, an add-on

Many houses have no awnings, and many people with one would rather not
automate it. So Shade Control works fully without them: awning settings,
rows and pages only appear for covers you set up as awnings, and the rest
of these pages never needs one. That's why everything awnings need is
described as an add-on, on a page of its own, even though it is built in
and there is nothing extra to install.

Once you set an awning up, it is part of the whole: it goes out as far as
Sun Exposure says is needed, comes in for wind and rain, and the blinds
behind it count its shade and stay open longer. See
[Awnings](docs/awnings.md).

## License

GNU General Public License v3.0, see [LICENSE](LICENSE).
