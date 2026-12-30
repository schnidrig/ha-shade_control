# Example: set and forget

A real house, set up with rules only: the modes stay on `auto`, there are
no automations around shade_control, and nobody has to think about the
blinds. This page shows the configuration and why each part is there.
Entity names are generic: replace them with your own.

For a house that follows a calendar instead, and wants the automation to
do everything, see [Example: on a schedule](example-on-a-schedule.md);
for one run by automations that set the modes, [Example: good night,
good morning](example-good-night.md).

## What the occupants want

The house is in central Europe: cold winters that need heating, warm
summers with hot spells that need cooling.

The occupants value daylight, and they want a low cooling bill. So in
summer the blinds block direct sunlight but let in as much daylight as
possible: the slats tilt just enough to keep the sun out. Only in hot
weather do the blinds close fully where the sun shines in.

The automation stays in the background. It takes over only where it
bothers nobody, and leaves the rest to the people in the house.

- **Evenings:** the blinds stay open until bedtime. Closing them then is
  part of going to bed, and people prefer doing it by hand to an
  automation closing them at a fixed time.
- **Mornings:** the same, the other way round. Someone who sleeps in
  doesn't want to be woken by blinds opening. Someone who gets up opens
  the blinds as a matter of course.
- **During the day:** shading is automatic. Nobody wants to watch the sun
  all day.
- **In winter:** the sun comes in, for free heating.
- **On holiday:** the house looks lived in. The blinds keep moving as if
  the occupants were at home.

## The house

- Blinds with slats, on every window. Some of the rooms are bedrooms.
- A sun sensor per window from
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure).
- An outdoor temperature averaged over 24 hours (here from the heat pump).
- Phones that tell Home Assistant who is home, so `zone.home` counts the
  people at home.

## Controller settings

| Setting | Value | Why |
|---|---|---|
| Shading season sensor | outdoor temperature average, 16 °C, 1 K hysteresis | Below about 16 °C the house needs heat, so the sun is let in. The 24-hour average doesn't jump with a single warm afternoon. |
| Hot season sensor | the same sensor, 20 °C, 1 K hysteresis | The house's own data: from an average of about 20 °C, the bedrooms go above 25 °C on most days. |
| Occupancy sensors | none | Presence comes from `zone.home` in the rows (see [below](#presence-from-zonehome)). |
| Shade delay / open delay | 0 / 15 min (defaults) | Shade at once; a passing cloud doesn't open the blinds. |
| Manual moves | the default: manual override until the target changes | Someone who moves a blind by hand during the day means it. The rules leave that blind alone for a while. |

### Each blind

| Setting | Value | Why |
|---|---|---|
| Sun sensor | sun_exposure *Sunshine* | On while the sun actually shines on the window. |
| Open delay only while … | sun_exposure *Clear-sky sun* | A cloud waits 15 minutes before the blind opens. When the sun moves behind an obstacle (a roof, a neighbouring house, the side of the window), the blind opens at once. |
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

# The night, empty house, hot season: lowered with the slats open
- id: night_away_hot
  name: Night, nobody home, hot season
  blind_conditions: [hot]
  conditions:
    - condition: numeric_state
      entity_id: zone.home
      below: 1
    - &night
      condition: or
      conditions:
        - condition: numeric_state
          entity_id: sun.sun
          attribute: elevation
          below: -15
        - condition: time
          before: "07:30:00"
  target: shade
  shade_action:
    shade_action: tilt
    shade_position: 0
    shade_tilt: 100

# The night, empty house: closed
- id: night_away
  name: Night, nobody home
  conditions:
    - condition: numeric_state
      entity_id: zone.home
      below: 1
    - *night
  target: closed

# The night, someone home: hands off
- id: night_home
  name: Night, someone home
  conditions:
    - condition: numeric_state
      entity_id: zone.home
      above: 0
    - *night
  target: hold

# What is down at dawn stays down until someone raises it
- id: keep_down_at_dawn
  name: "Down at dawn: keep until raised"
  blind_conditions: [is_blind, cover_not_open]
  conditions:
    - condition: numeric_state
      entity_id: zone.home
      above: 0
    - condition: numeric_state
      entity_id: sun.sun
      attribute: elevation
      below: -6
  target: hold
  keep_until_raised: true
  keep_while:
    - condition: numeric_state
      entity_id: zone.home
      above: 0
    - condition: time
      before: "12:00:00"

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

`&night` / `*night` only shorten this page: you can also write the
condition out in each row. The
four night and dawn rows are also built-in
[recipes](rules.md#recipes); this house changed their dusk to −15° and
their presence to `zone.home`.

### The bedrooms

Each bedroom blind has one extra row of its own (the blind's ⚙ >
[Rules of this blind](rules.md#per-blind-differences)), placed below the mode rows:

```yaml
- id: bedroom_dawn
  name: "Bedroom at dawn: close until raised"
  conditions:
    - condition: numeric_state
      entity_id: zone.home
      above: 0
    - condition: numeric_state
      entity_id: sun.sun
      attribute: elevation
      above: -6
      below: -4
    - condition: time
      before: "07:30:00"
  target: closed
  keep_until_raised: true
  keep_while:
    - condition: numeric_state
      entity_id: zone.home
      above: 0
    - condition: time
      before: "12:00:00"
  after: mode_set
```

## Why each part is there

### During the day: shade, and winter sun

The default rows do this. *Sun: shade* shades while the sun shines on the
window, but only in the shading season. Below 16 °C there is no shading
season, so in winter the sun comes in and heats the house for free.

*Heat: close fully* sits above it. In the hot season it closes a blind
fully while the sun shines on it: in a heatwave, keeping the heat out
matters more than daylight. Where the sun doesn't shine, the blinds stay
open.

Someone who moves a blind by hand during the day starts a
[manual override](manual-override.md): the rules leave that blind alone
for a while, then take over again.

### The evening: open until bedtime

*Night, someone home* holds from dusk: shade_control sends nothing, so the
blinds stay as they are. The occupants close them by hand when they go to
bed.

Without this row, *Otherwise open* would apply at night too. A blind
closed at bedtime would start a manual override, and the override ends
when the target changes; the next change, a re-send or turning the master
switch on would send *open* in the middle of the night. With the hold
row, nothing is sent at night at all.

### The morning: down stays down

This is the job of *Down at dawn: keep until raised*. Its condition holds
at night while a blind isn't fully open. When the sun rises above −6°
(dawn), the condition ends, but the row keeps holding: it is
[kept until raised by hand](rules.md#keep-until-raised-by-hand).

- **Someone sleeps in:** their blinds stay down. Nothing opens at 07:30,
  nothing wakes them.
- **Someone gets up and raises a blind:** that move ends the hold at once,
  without starting a manual override. The rules take over: the blind
  shades if the sun shines in, or stays open. People usually open all the
  blinds in one go and don't check each room for sun; the rules do that
  for them.
- **Moves during the night don't count.** The row only latches at dawn,
  so opening and closing a blind at night changes nothing. Lowering it
  further after dawn doesn't end the hold either: only a move up does.
- **A blind left fully open** has nothing to keep. It follows the rules
  from 07:30.

Two limits stop the hold if nobody ever raises the blind:

- **Everyone leaves the house:** no one is there to raise the blinds, so
  the rules take over and shade or open as usual.
- **12:00:** in case Home Assistant missed the move up (for example, a
  remote it doesn't see), the blinds don't stay down all day.

### The bedrooms: dark at dawn

In summer, dawn comes long before anyone gets up, and the light wakes
people. Some like to sleep with the blinds partly open. *Bedroom at dawn*
closes the bedroom blinds fully at dawn, if dawn is before 07:30, and they
then stay closed until someone raises them.

The row applies only between −6° and −4°, the first minutes after dawn. A
blind raised after that isn't closed again. It sits above the night rows,
so it wins over *Night, someone home*. In midwinter, dawn can come after
07:30; then the row doesn't apply and the bedrooms are left as their
occupants left them.

### Nobody home: presence simulation

An empty house should look lived in, so the blinds move as the occupants
would move them:

- **From dusk:** *Night, nobody home* closes every blind once the sun is
  below −15°. That is well after sunset, about when people go to bed, not
  at the first twilight.
- **In the morning:** at 07:30 the night rows end and the usual rules
  take over: the blinds open, or shade where the sun shines in. The
  latch doesn't apply, because nobody is home.
- **During the day:** shading and winter sun work as usual.

So on holiday nothing needs to be switched. A day trip that ends after
dusk closes the blinds too; coming home turns the row into *Night,
someone home*, which holds them where they are.

*Night, nobody home, hot season* sits above it. In the hot season it
lowers the blinds with the slats open, instead of closing them: from the
outside the house still looks shut for the night, but the rooms can give
off heat through the windows overnight.

### Presence from `zone.home`

`zone.home` counts the people at home (`person` entities in the home
zone). `above: 0` means someone is home, `below: 1` means nobody is. It
needs no helper, and it already knows when everyone is away on holiday.

The rows use it in Home Assistant conditions rather than the controller's
occupancy sensors, because those take only on/off entities. The latch's
*keep only while* needs it as a condition anyway.

### Times and angles

| Value | Why |
|---|---|
| Dusk: sun below −15° | Well after sunset: open until bedtime, and an empty house closes about when people go to bed. In central Europe in June this is around 23:00. |
| Night until 07:30 | When the house usually gets up. The night rows end by the clock, not at dawn, so in summer an empty house doesn't open at four in the morning. |
| Dawn: sun at −6° | Civil dawn, when it gets light outside. From here a blind that is down stays down. |
| Bedroom window: −6° to −4° | A short pulse right after dawn, so the bedroom blinds close once and are left alone after that. |
| Latch at the latest until 12:00 | A fallback if a move up is never seen. |

## What is left to people

- **Bedtime:** closing the blinds.
- **Getting up:** raising them.
- **Anything unusual:** a mode on the dashboard, or the master switch.
  Modes set by hand win over the night rows, and set back to `auto` the
  rules decide again.

No automations, no scripts, no calendar: the rules work out on their own
who is home, whether it is day or night, and what the occupants did with
the blinds.

## Before relying on it

Check that Home Assistant notices when a blind is raised with a remote or
a wall switch. If it doesn't, the morning hold always lasts until 12:00.
