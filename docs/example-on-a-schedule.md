# Example: on a schedule

A house whose occupants live by a fixed schedule, keep it in a calendar,
and want the house to do everything for them. Nobody wants to move a
blind by hand: the blinds close in the evening, open in the morning,
shade in the sun and look after the house while everyone is away, all by
themselves. This page shows the configuration and why each part is
there. Entity names are generic: replace them with your own.

For the opposite approach, with the automation in the background and
people moving the blinds as they like, see
[Example: set and forget](example-set-and-forget.md); for automations
that set the modes, [Example: good night, good morning](example-good-night.md).

## What the occupants want

The house is in central Europe: cold winters that need heating, warm
summers with hot spells that need cooling.

The occupants get up and go to bed at the same times every week, and plan
everything else in a calendar. They want the blinds to follow both, and
not to have to touch them.

- **Evenings:** every blind closes when it gets dark, or at bedtime,
  whichever comes first. Nobody sits in a lit room with open blinds.
- **Mornings:** the bedrooms wake up gently: the slats open a little
  before the wake-up time. At the wake-up time every blind opens, but not
  before sunrise.
- **During the day:** shading is automatic, and in winter the sun comes
  in, for free heating.
- **Sleeping in:** an event in the calendar keeps the house dark for
  longer.
- **On holiday:** the house keeps to its schedule, so it looks lived in.
  Where the sun shines in, the blinds close fully: nobody needs the
  daylight, and the rooms stay cool.
- **Window cleaning:** an event in the calendar opens every blind, sun or
  not.
- **When the automation gets it wrong:** no automation is perfect. Then
  they move the blind by hand, and the house leaves it there for a while.

## The house

- Blinds with slats, on every window. Two of the rooms are bedrooms.
- A sun sensor per window from
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure).
- An outdoor temperature averaged over 24 hours.
- A calendar just for the house, `calendar.house`, that the occupants
  edit on their phones ([how](#the-calendar-step-by-step)).
- Two *Schedule* helpers (**Settings > Devices & services > Helpers >
  Create helper > Schedule**) with the weekly routine:

| Helper | On | Example |
|---|---|---|
| `schedule.sleep` | while the house sleeps | to bed at 22:30 Sunday to Thursday, at 23:30 on Friday and Saturday; up at 06:30 Monday to Friday, at 08:00 at the weekend |
| `schedule.wake_up` | the last 20 minutes before getting up | Mon–Fri 06:10–06:30, Sat and Sun 07:40–08:00 |

A schedule block ends at midnight, so a night is two blocks: 22:30–24:00
on one day, 00:00–06:30 on the next.

### The calendar

The calendar holds the exceptions to the weekly routine. Each event's
title says what it is for, written exactly like this:

| Event | When | What the blinds do |
|---|---|---|
| **Away** | whole days, from the day you leave to the day you come back | keep the schedule; close fully where the sun shines in |
| **Sleep in** | from midnight until you want to get up, e.g. Sunday 00:00–10:00 | closed, also after sunrise |
| **Open** | e.g. 08:00–12:00 for the window cleaner | open, whatever the sun or the schedule says |

The calendar shows one event at a time, so its events mustn't overlap.
That's why the house has a calendar of its own, apart from the family's
appointments. There's no need to put *Sleep in* inside an *Away* trip:
nobody is there to sleep in.

New to calendars in Home Assistant? [The calendar, step by
step](#the-calendar-step-by-step), at the end, shows how to set one up
and add events, also as a series.

## Controller settings

| Setting | Value | Why |
|---|---|---|
| Shading season sensor | outdoor temperature average, 16 °C, 1 K hysteresis | Below about 16 °C the house needs heat, so the sun is let in. |
| Hot season sensor | the same sensor, 20 °C, 1 K hysteresis | In hot weather the blinds close fully where the sun shines in. |
| Occupancy sensors | none | The calendar says when the house is empty, not the phones. |
| Shade delay / open delay | 0 / 15 min (defaults) | Shade at once; a passing cloud doesn't open the blinds. |
| Manual moves | the default: manual override until the target changes | See [below](#when-the-automation-gets-it-wrong). |

### Each blind

| Setting | Value | Why |
|---|---|---|
| Sun sensor | sun_exposure *Sunshine* | On while the sun actually shines on the window. |
| Open delay only while … | sun_exposure *Clear-sky sun* | A cloud waits 15 minutes before the blind opens. When the sun moves behind an obstacle, the blind opens at once. |
| Shade action | the default (slats that block the sun) | As much daylight as possible while no direct sun gets in. |

## The rule list

The default list, with four rows added below the mode rows. Rows are
checked from the top; the first one that applies sets the target.

It's written as YAML here because that's short to read. Add the four rows
in the [row editor](rules.md#a-row-in-the-editor), one form each, or
paste the whole list into **Configure > Rule list > Edit the list as
YAML**.

```yaml
# The default rows: protection, master switch, override, modes
- id: wind
  name: Wind protection
  blind_conditions: [wind]
  target: protected
- id: rain
  name: Rain protection
  blind_conditions: [rain]
  target: protected
- id: master_off
  name: Master switch off
  blind_conditions: [master_off]
  target: simulation
- id: override
  name: Manual override
  blind_conditions: [override]
  target: hold
- id: mode_manual
  name: Mode is manual
  modes: [manual]
  target: hold
- id: mode_set
  name: Mode is open, closed or shade
  modes: [open, closed, shade]
  target: mode

# Calendar: open
- id: calendar_open
  name: "Calendar: open"
  conditions:
    - condition: state
      entity_id: calendar.house
      state: "on"
    - condition: state
      entity_id: calendar.house
      attribute: message
      state: Open
  target: open

# Calendar: sleep in
- id: sleep_in
  name: "Calendar: sleep in"
  conditions:
    - condition: state
      entity_id: calendar.house
      state: "on"
    - condition: state
      entity_id: calendar.house
      attribute: message
      state: Sleep in
  target: closed

# Night: closed while it's dark or the house sleeps
- id: night
  name: "Night: closed"
  conditions:
    - condition: or
      conditions:
        - condition: numeric_state
          entity_id: sun.sun
          attribute: elevation
          below: -3
        - condition: state
          entity_id: schedule.sleep
          state: "on"
  target: closed

# Away: close fully in the sun, all through the shading season
- id: away_sun
  name: "Away: close fully in the sun"
  blind_conditions: [sun, season]
  conditions:
    - condition: state
      entity_id: calendar.house
      state: "on"
    - condition: state
      entity_id: calendar.house
      attribute: message
      state: Away
  target: shade
  shade_action:
    shade_action: tilt
    shade_position: 0
    shade_tilt: 0
  blind_delays: true

# The default rows: heat, sun, otherwise open
- id: heat
  name: "Heat: close fully"
  blind_conditions: [sun, hot]
  target: shade
  shade_action:
    shade_action: tilt
    shade_position: 0
    shade_tilt: 0
  blind_delays: true
- id: sun
  name: "Sun: shade"
  blind_conditions: [sun, season]
  target: shade
  blind_delays: true
- id: default
  name: Otherwise open
  target: open
```

The calendar rows check both the state and the title: a calendar's
`message` also names the *next* event while none is running, so the title
alone isn't enough. *Calendar event running* in the
[recipes](rules.md#recipes) gives you a row like these to start from.

### The bedrooms

Each bedroom blind has one extra row of its own (the blind's ⚙ >
[Rules of this blind](rules.md#per-blind-differences)), placed just above *Night: closed*:

```yaml
- id: wake_up
  name: "Wake-up: slats half open"
  conditions:
    - condition: state
      entity_id: schedule.wake_up
      state: "on"
  target: shade
  shade_action:
    shade_action: tilt
    shade_position: 0
    shade_tilt: 50
  after: sleep_in
```

## Why each part is there

### The night: dark or asleep

*Night: closed* applies while the sun is below −3° **or** the house
sleeps. So the blinds close at whichever comes first in the evening, and
open at whichever comes last in the morning:

| | Closes | Opens |
|---|---|---|
| Winter, a workday | at dusk, about 17:00 | at sunrise, about 07:50 (after the 06:30 wake-up) |
| Summer, a workday | at dusk, about 22:00 | at the wake-up time, 06:30 (after sunrise) |
| Summer, a Saturday | at dusk, about 22:00 | at the wake-up time, 08:00 |

In central Europe it's always dark before 22:30, so in the evening the
blinds close at dusk, and the sleep schedule matters in the morning.
Further north, where summer evenings stay light past bedtime, it closes
them at bedtime too.

The bedrooms close and open with the rest of the house. Closing at dusk
also keeps in the heat in winter: a closed blind is one more layer in
front of the glass.

### The morning: a gentle wake-up

The bedroom row *Wake-up: slats half open* sits above the night row, so
for the 20 minutes of `schedule.wake_up` it wins: the blinds stay down,
but the slats open halfway and let the morning light in. At the end of
the night the blinds open fully, or shade if the sun shines in.

In winter the wake-up comes before sunrise. The slats still open, which
does no harm in the dark; the blinds then wait for the sun to rise.

### Sleeping in

*Calendar: sleep in* sits above the night row, so while the event runs,
every blind stays closed, even after sunrise and after the usual wake-up
time. It also beats the bedrooms' wake-up row: no slats open at 06:10.
When the event ends, the rules decide as usual: open, or shade where the
sun shines in.

The event can start the evening before, at any time before the night
ends: from then on, it's the event that keeps the house dark.

### During the day: shade, and winter sun

The default rows do this. *Sun: shade* shades while the sun shines on the
window, but only in the shading season. Below 16 °C there is no shading
season, so in winter the sun comes in and heats the house for free.

*Heat: close fully* sits above it. In the hot season it closes a blind
fully while the sun shines on it: in a heatwave, keeping the heat out
matters more than daylight.

### Away: lived in, and cool

During an *Away* event the night row works as always: the blinds close
in the evening and open in the morning on the house's schedule, so from
the outside the house looks lived in. Nothing needs to be switched.

*Away: close fully in the sun* goes further than the sun row. Nobody needs
daylight in an empty house, so all through the shading season the blinds
close fully wherever the sun shines in, not only in the hot season. The
house doesn't heat up while nobody is there to open a window. In winter
(outside the shading season) the row doesn't apply, and the sun still
heats the house.

### Window cleaning

*Calendar: open* sits above everything but protection, the master switch,
the manual override and the modes: while the event runs, every blind
opens, even at night or in the sun. Wind protection still wins: in a
storm, the blinds stay up anyway.

### When the automation gets it wrong

The occupants don't plan to move the blinds, but no automation is
perfect: an event missing from the calendar, a guest who wants to nap,
the sun on a screen that the rules don't know about. Then someone moves
the blind by hand, and the default row *Manual override* holds it there:
the house sends it nothing until its target changes, for example when the
sun leaves the window or the night begins. From then on, the rules decide
again.

So the row stays in the list, even in a house that runs on its own. If
the same move by hand keeps coming back, it's a rule that's missing: a
calendar event, or a row for that room.

### Times and angles

| Value | Why |
|---|---|
| Dark: sun below −3° | Shortly after sunset, about when the lights go on inside. In the morning, the blinds wait for the same light. |
| Wake-up: 20 minutes, slats at 50 % | Enough light to wake up to, not enough to dazzle. |

## What is left to people

- **Keeping the calendar:** *Away*, *Sleep in*, *Open*.
- **Changing the routine:** the two schedule helpers, when bedtime or the
  alarm changes for good. Keep the wake-up schedule ending where the sleep
  schedule does.
- **When the automation gets it wrong:** moving the blind by hand, until
  its target next changes.
- **Anything unusual:** a mode, from a script, a voice command or the
  dashboard. Modes set by hand win over the calendar and the night rows;
  set back to `auto`, the rules decide again.

The master switch stays on. No automations, no scripts: the rules read
the calendar and the schedules themselves.

## Before relying on it

- Use [test mode](testing.md) to try a night, a wake-up and an *Away*
  day before they happen: set the inputs by hand and see what each blind
  would do.
- Check the event titles: *Away*, *Sleep in* and *Open*, written exactly
  as in the rows. A typo means the event is ignored.
- Check that `calendar.house` is `on` during an event, including a
  whole-day one, on the **Developer tools > States** page. While no event
  runs it's `off`, and its `message` already names the next event.

## The calendar, step by step

For readers new to calendars in Home Assistant: how to make the house's
calendar, add events to it, and add a button for sleeping in.

### Setting up the calendar

Home Assistant has calendars of its own. A *Local Calendar* is the
simplest: it lives in Home Assistant, needs no account, and everyone in
the house can edit it in the app.

1. **Settings > Devices & services > Add integration > Local Calendar.**
2. Name it *House*. That gives `calendar.house`.

It appears in **Calendar** in Home Assistant's sidebar, on the web and in
the companion app on the phone, next to any other calendars you have.

A calendar of another service, such as Google Calendar or a CalDAV
calendar, works too, if you prefer to edit it there: add its integration
and use its calendar entity in the rows. Home Assistant checks such
calendars from time to time, so a new event may take a few minutes to
count.

### Adding an event

In **Calendar**, choose **Add event** (or tap the day), then:

- **Calendar:** *House*.
- **Title:** exactly *Away*, *Sleep in* or *Open*.
- **Start** and **end**.
- **All day** for *Away*: from the first day nobody is home to the last.
  If you leave in the afternoon, give the event a start time instead: an
  all-day event counts from midnight, and the blinds would close fully in
  the sun while you're still packing.
- **Repeat**, to make it a series: every day, week, month or year, also
  every second week, or until a date. A window cleaner who comes every
  month, say, or sleeping in every second Sunday, which a schedule
  helper can't do: it repeats every week. Changing or deleting an event
  of a series then asks whether it's for this event only, or for this
  one and all after it. So you can drop one Sunday, or end the series.

A *Sleep in* for Sunday morning: title *Sleep in*, not all day, start
Sunday 00:00, end Sunday 10:00. Saturday evening the blinds close at dusk
as always; on Sunday they open at 10:00, or shade where the sun shines in.
With **Repeat** every two weeks, that's every second Sunday.

### A button for sleeping in

Opening the calendar late in the evening is a chore. A script can add the
event instead: **Settings > Automations & scenes > Scripts > Add script >
⋮ > Edit in YAML**:

```yaml
alias: Sleep in tomorrow
icon: mdi:sleep
sequence:
  - variables:
      # After midnight, "tomorrow" is today
      day: "{{ today_at() if now().hour < 5 else today_at() + timedelta(days=1) }}"
  - action: calendar.create_event
    target:
      entity_id: calendar.house
    data:
      summary: Sleep in
      start_date_time: "{{ day }}"
      end_date_time: "{{ day + timedelta(hours=10) }}"
```

It adds *Sleep in* from 00:00 to 10:00 on the next morning. Put it on the
dashboard as a button, or expose it to Assist and say "Sleep in
tomorrow". To get up earlier after all, delete the event in the calendar.
