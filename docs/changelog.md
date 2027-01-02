# Changes

The changes are listed by date, newest first, and only those you would
notice. Changes to the docs alone are at the end of each day.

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
