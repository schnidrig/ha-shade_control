# Changes

The changes are listed by date, newest first, and only those you would
notice. Changes to the docs alone are at the end of each day.

## Unreleased (branch awnings)

- *What the rules look at* is now only on the Decisions page, no longer on
  the Blinds page. The sun sensors of the windows and awnings come last in
  it, under their own heading. The dashboard option `inputs` applies there.
- *Several blinds at once* is as wide as the Blinds page, with its groups
  side by side where there is room.
- The recipe *Down at dawn: keep until raised* is for blinds only: it used
  to keep an awning that was in at dawn in until noon. A row added
  earlier stays as it is: add the blind condition *Is a blind* to it.
- The Decisions page names an awning's inputs (extension, valance, valance
  cover) and a blind's *Open limit with awning*, instead of showing their keys.
- A manual override ended by a hold row (such as *Door lockout*: raised
  by hand, then the door opened) no longer leaves the blind where the hand
  put it: when the hold ends, the target is sent even if it was the last
  command before the hand move.
- **[Awnings](awnings.md)** (optional): an awning can follow
  sun_exposure's *Clear-sky extension*, going out just as far as needed;
  *Furthest out* and *Least out* limits; a motorised valance that follows
  its own sensor (its cover counts like an awning's: 0 % up).
- An awning's mode *Manual* is now labelled *By hand*.
- On the dashboard, an awning with a fixed shade position that sun_exposure
  describes is shown like one that follows the extension: sun_exposure's
  awning card below it, no window's view, in its place along the house.
- A new awning that follows sun_exposure gets its *Sunshine* as the sun
  sensor and its *Clear-sky awning needed* for the open delay. On the
  dashboard, such awnings are in their order along the house.
- Editing a blind or awning added before its awning was described in
  sun_exposure fills in sun_exposure's sensors: the extension (and
  valance) of an awning, the *Open-limit sensor with awning* and *Shaded
  by* of a blind behind one.
- On the dashboard, blinds whose windows sun_exposure places on a facade
  are in their order along it, as on sun_exposure's pages.
- **Blinds behind an awning** follow sun_exposure's *Open limit with
  awning*, wherever the awning is (also moved by hand), and hold while it
  moves. Their new switch **Ignore the awning** makes them shade as if
  there were no awning (great heat); the blind card shows it as a button.
- **Dry after rain:** an awning taken in wet by rain protection goes out
  for a while to dry once rain and wind have stopped.
- The default rule list has two new rows for awnings: *Dry after rain*
  (row 7) and *Nobody home: awnings in* (row 9, below the heat row); a
  blind never matches them. An edited list keeps its rows.
- The card of an awning with a motorised valance has a row for the
  valance, with up, stop and down. A valance moved by hand stays until
  its sensor asks for another position, or the awning comes in.
- The blind card no longer flickers while its cover moves.
- A row's own shade action can say **Ignore the awning**.
- New blind conditions: *Is an awning*, *Is a blind*, *Drying after
  rain*. New recipes: *Awning not needed: in*, *Frost: awning in*.
- On the dashboard's *Awnings* page, an awning that follows sun_exposure's
  *Clear-sky extension* also gets sun_exposure's awning card: its
  preview, how far out it should be, and what its windows and areas need.
  Its own card no longer shows one window's view, and its *Sun now,
  until …* / *Next sun …*, its bar of today and the clear-sky sun lane
  on its *Decisions* page count the sun on any of its windows and areas.

## v0.2.0 (2027-01-02)

The season can be set by hand (below). Requires Home Assistant 2026.12 or
later.

## 2027-01-02

- New: **[set the season by
  hand](wind-and-season.md#setting-the-season-by-hand)** with
  `select.shade_control_season`, also on the dashboard: *No shading* lets
  the sun in, *Shading* shades, *Heat* closes fully, whatever the
  temperature. *Automatic*, the default, leaves it to the sensors as
  before.

## v0.1.1 (2026-12-29)

Hiding the original cover is now a choice, and its voice and label settings
move with its ID (below).

## 2026-12-29

- *Hide the original cover* is now a choice, off by default: in a new
  blind's form, and as a checkbox when adding several blinds. Blinds that
  have it on keep it.
- With *Hide the original cover*, the original's voice aliases, labels,
  icon and voice assistant exposure now move to the paced cover with its
  ID, so voice commands and label targets reach the paced cover. Turning
  it off or removing the blind moves them back. (Covers hidden before keep
  theirs where they are.)
- Docs: Shade Control is in the HACS default list, so the README says to
  search for it; *Getting started* says covers keep their IDs unless
  *Hide the original cover* is ticked.

## 2026-12-21

- **Facade groups no longer go missing after a restart.** When Home
  Assistant started Shade Control before the windows' sun sensors were
  ready, the covers for the facades (such as *North facade*) stayed
  unavailable until a reload.
- Docs: more dashboard screenshots: a whole day's log, a hot night and
  the master switch.

## v0.1.0 (2026-12-18)

The first release, with all the changes below.

## 2026-12-18

- **New installations start with the [master switch](wind-and-season.md#master-switch)
  off.** Nothing moves until you turn on *Automation*; until then the
  dashboard shows what would happen. An existing installation keeps its
  state.
- **Shade closes the blind by default**, as that works on every cover.
  An existing installation that never chose a [shade
  action](shade-actions.md#shade-actions) keeps the favourite position.
- **[Slats in steps](shade-actions.md#slats-in-steps):** for blind
  controllers that turn the slats by whole motor steps, give the number of
  tilt steps. Every tilt then falls on a step, and the slats are re-homed
  every few re-tilts.
- A row kept until raised by hand now ends without a manual override
  when the blind is raised fully open.
- Docs: a new README; new pages on the [dashboard](dashboard.md),
  [which covers work](covers.md), [troubleshooting](troubleshooting.md)
  and the [words used](glossary.md); the examples [on a
  schedule](example-on-a-schedule.md) and [good night, good
  morning](example-good-night.md); screenshots across the docs; the
  recipes grouped, and the manual override page split into shorter
  parts; screenshots of the rule editor and a blind's settings, and
  which form field is which YAML field; what you can leave out, in the
  README.

## 2026-12-15

- The blind card shows today's sun as a bar.

## 2026-12-14

- A blind moved by hand while its target was *hold* (lowered by remote
  at night, say) gets the next target, even if it is the same as the
  last command.

## 2026-12-13

- **Hand moves are judged when they end:** changes with less than 5 s
  between them are one move, judged from where it began to where it
  stopped. A remote's wheel and its correction count once.
- Slats turned by a lift no longer count as a slat move.
- Remote presses just after Shade Control's own command are told apart
  from the command's own moves.
- A move by hand while the target is *hold* starts no manual override if
  the override would end at the next target change anyway.
- Every hand move is recorded (who, from where to where) and shown on the
  dashboard.
- After a restart, the first re-tilt starts from the cover's tilt and no
  longer comes late.
- The blind card shows the window's view; the cards follow your
  profile's time format; the inputs card shows full names.

## 2026-12-12

- **[Group covers](paced-covers.md#group-covers):** all blinds, all
  awnings, each floor and each facade, paced.
- **Dashboard cards** for your own dashboards: blind, groups, status,
  why, timeline, log, rule inputs and sensors. The timeline and log go
  back to earlier days.
- The 24 h history graph names its lines; the forecast shows the
  clear-sky periods of today.

## 2026-12-11

- **[Dashboard](dashboard.md):** a ready-made dashboard with the Blinds,
  Awnings and Decisions pages, and sun_exposure's pages after them.
- **The master switch is a simulation:** off, the rules still run and
  show their targets (dashed), but nothing is sent.
- An awning's mode and target say *In* and *Out*.
- A blind's target sensor names the entities its rules look at.

## 2026-12-10

- **[Keep until raised by hand](rules.md#keep-until-raised-by-hand):** a
  row option that keeps the row until someone raises the blind.
- **Recipes:** night and dawn recipes in place of the evening ones.
- `shade_control.set_mode` takes `send: false`, to set a mode without
  sending.

## 2026-12-09

- A manual override starts only from a big enough move: 15 % position or
  50 % tilt by default.

## 2026-12-08

- Block the sun and the open limit are set on the controller, and each
  blind can have its own.
- Tilt and lift that follow the sun are rounded to the closed side, so a
  sinking sun no longer gets through the slats between two steps.
- New default slats and calibration for block the sun.

## 2026-12-05 to 2026-12-07: the first version

- The rule list: rows of conditions and targets, checked from the top,
  each editable, movable and removable, on the controller and per blind.
- Blind conditions, Home Assistant conditions, modes, recipes and test
  mode.
- Wind, rain, window, occupancy, shading season and hot season inputs.
- Each blind setting follows the controller or has the blind's own
  value.
- Lowest and highest positions per blind.
- Paced covers, with a gap between commands.
