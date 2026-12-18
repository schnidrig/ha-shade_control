# Example: good night, good morning

A house where the blinds follow the people's routines: they say good
night, and the blinds close; they say good morning, and the blinds open,
or shade where the sun shines in. The rule list stays at the default and
does the shading and the protection. A few Home Assistant automations
set the modes for the rest. This page shows them and why each part is
there. Entity names are generic: replace them with your own.

The other examples do it all with rules:
[set and forget](example-set-and-forget.md) and
[on a schedule](example-on-a-schedule.md). This one shows the other way
from the README: [simple rules, the rest by
control](../README.md#one-job-done-well).

## What the occupants want

- **Bedtime:** when they go to bed, every blind closes. Bedtime is
  different every night, so they say so: a button by the bed, an NFC tag
  or "Good night" to the voice assistant.
- **Getting up:** when they get up, the blinds go back to the rules: open,
  or shade where the sun shines in. Again, they say so, or the alarm on
  the phone does it.
- **Out for the evening:** if nobody is home after dark, the house says
  good night by itself.
- **A film:** when the TV plays a film, the living room gets dark, and
  light again when it ends.
- **A fire:** if a smoke detector goes off, every blind opens and stays
  open, so the windows are free as ways out and for the fire brigade.

## Why automations, and not rows

A row in the rule list looks at states: it applies while its condition
is true, and stops when it isn't. An automation reacts to events, and
the mode it sets stays until something changes it. Each part of this
house needs one of these:

| Part | Why an automation |
|---|---|
| Good night | a button press is an event, and bedtime has no fixed time |
| Good morning | the alarm being stopped on a phone is an event |
| Out for the evening | closing at dusk is a row's job, but then the blinds would open the moment someone comes home late; as a mode they stay closed until good morning |
| A film | the living room goes back to the rules when the film ends, but only by day |
| A fire | the blinds must stay open after the smoke has cleared |

Modes set by an automation rank like modes set by hand: above your own
rows, below wind and rain protection.

## The house

- Blinds with slats on every window, and an awning on the terrace.
- A sun sensor per window from
  [sun_exposure](https://github.com/schnidrig/ha-sun_exposure).
- Phones that tell Home Assistant who is home, so `zone.home` counts the
  people at home.
- A button by the bed (`event.bedside_button`), and an NFC tag on the
  bedroom door.
- A TV or media player that says when it plays a film
  (`media_player.living_room_tv`).
- Smoke detectors in Home Assistant (`binary_sensor.smoke_hall`,
  `binary_sensor.smoke_kitchen`).

## Shade Control settings

The [default rule list](rules.md#the-default-list), unchanged: wind and
rain protection, the master switch, the manual override, the modes, then
heat, sun and otherwise open. The controller and the blinds are set up
as in [Getting started](../README.md#getting-started), with the sun
sensors from sun_exposure.

All the blinds stay on `auto` during the day. The automations change
only blinds whose mode they expect: good night closes the blinds that
are on `auto`, good morning sets back to `auto` the ones that are
`closed`. A blind someone has put on `manual` or `open` is left alone.

## The scripts

The two scripts do the work. The automations, buttons and the voice
assistant only start them. Add them under **Settings > Automations &
scenes > Scripts > Add script > ⋮ > Edit in YAML**.

### Good night

```yaml
alias: Good night
icon: mdi:weather-night
sequence:
  # The bedroom first: if someone has already lowered the blind,
  # it stays where it is, slats and all
  - if:
      - condition: state
        entity_id: select.bedroom_mode
        state: auto
    then:
      - action: shade_control.set_mode
        target:
          entity_id: select.bedroom_mode
        data:
          mode: closed
          send: "{{ not is_state('cover.bedroom', 'closed') }}"
  # Then every other blind that is on auto
  - action: shade_control.set_mode
    target:
      entity_id: >
        {{ integration_entities('shade_control')
           | select('match', 'select\.') | select('is_state', 'auto') | list }}
    data:
      mode: closed
```

### Good morning

```yaml
alias: Good morning
icon: mdi:weather-sunny
sequence:
  # Every blind that good night closed goes back to the rules
  - action: shade_control.set_mode
    target:
      entity_id: >
        {{ integration_entities('shade_control')
           | select('match', 'select\.') | select('is_state', 'closed') | list }}
    data:
      mode: auto
```

## The automations

Add them under **Settings > Automations & scenes > Create automation >
⋮ > Edit in YAML**.

### Good night: the button and the voice

```yaml
alias: Good night
triggers:
  - trigger: state
    entity_id: event.bedside_button
    not_from: unavailable
  - trigger: conversation
    command: Good night
actions:
  - action: script.good_night
```

### Good morning: the voice and the phone's alarm

```yaml
alias: Good morning
triggers:
  - trigger: conversation
    command: Good morning
  - trigger: event
    event_type: good_morning
  # Fallbacks: at 08:00 if nobody is home, at noon in any case
  - trigger: time
    at: "08:00:00"
    id: early
  - trigger: time
    at: "12:00:00"
conditions:
  - condition: or
    conditions:
      - condition: not
        conditions:
          - condition: trigger
            id: early
      - condition: numeric_state
        entity_id: zone.home
        below: 1
actions:
  - action: script.good_morning
```

### The tag on the bedroom door

```yaml
alias: Bedroom door tag
triggers:
  - trigger: tag
    tag_id: bedroom-door
actions:
  # By day good morning, after dark good night
  - if:
      - condition: state
        entity_id: sun.sun
        state: above_horizon
    then:
      - action: script.good_morning
    else:
      - action: script.good_night
```

### Out for the evening

```yaml
alias: Good night, nobody home
triggers:
  - trigger: numeric_state
    entity_id: sun.sun
    attribute: elevation
    below: -6
  - trigger: numeric_state
    entity_id: zone.home
    below: 1
conditions:
  - condition: numeric_state
    entity_id: zone.home
    below: 1
  - condition: numeric_state
    entity_id: sun.sun
    attribute: elevation
    below: -6
actions:
  - action: script.good_night
```

### A film

```yaml
alias: Film in the living room
mode: single
triggers:
  - trigger: state
    entity_id: media_player.living_room_tv
    to: playing
conditions:
  - condition: state
    entity_id: media_player.living_room_tv
    attribute: media_content_type
    state: movie
  - condition: state
    entity_id: select.living_room_mode
    state: auto
actions:
  - action: shade_control.set_mode
    target:
      entity_id: select.living_room_mode
    data:
      mode: closed
  # A pause of up to 5 minutes isn't the end of the film
  - wait_for_trigger:
      - trigger: state
        entity_id: media_player.living_room_tv
        from: playing
        for: "00:05:00"
    timeout: "04:00:00"
  # After dark the room stays closed: good morning opens it
  - condition: state
    entity_id: sun.sun
    state: above_horizon
  - condition: state
    entity_id: select.living_room_mode
    state: closed
  - action: shade_control.set_mode
    target:
      entity_id: select.living_room_mode
    data:
      mode: auto
```

### A fire

```yaml
alias: "Smoke: open every blind"
triggers:
  - trigger: state
    entity_id:
      - binary_sensor.smoke_hall
      - binary_sensor.smoke_kitchen
    to: "on"
actions:
  - action: shade_control.set_mode
    target:
      entity_id: >
        {{ integration_entities('shade_control')
           | select('match', 'select\.') | list }}
    data:
      mode: open
```

## Why each part is there

### Good night

Every blind on `auto` gets the mode `closed`, and modes rank above the
rules: the sun, the heat and *Otherwise open* no longer move it. The
blinds stay closed all night, whatever time it is, until good morning.

The bedroom comes first, for one reason: someone who went to bed early
may already have lowered the blind by hand, with the slats a little open
the way they like it. Then `send: false` sets the mode without sending a
command, so the blind stays as it is. Otherwise it closes like the rest.

### Good morning

Every blind that is `closed` goes back to `auto`, and the rules decide at
once: open, or shade where the sun shines in. Nobody has to check each
room for sun.

The phone's alarm can say good morning too. On an iPhone, a personal
automation in the Shortcuts app, *When an alarm is stopped*, can fire the
event `good_morning` through the Home Assistant app. On Android, an app
such as Tasker can do the same through the companion app. Then the
blinds open when the alarm is stopped, not at a fixed time, and on the
days nobody sets one they stay down until someone says good morning, or
until noon.

The NFC tag on the bedroom door does both, with the phone held to it on
the way in or out: after dark it says good night, by day good morning.

Two fallbacks keep the blinds from staying closed all day: at 08:00 if
nobody is home, and at noon in any case.

### Out for the evening

When nobody is home at dusk (the sun 6° below the horizon), or everyone
leaves after dusk, the house says good night by itself. The blinds then
stay closed when someone comes home late, as they would after their own
good night. On
holiday this happens every evening, and the 08:00 fallback opens the
house every morning: it looks lived in, without a single extra row.

### A film

When the TV starts playing a film, the living room goes to `closed`, but
only if it was on `auto`: a blind that someone has set by hand stays
as it is. When the film ends, or has been paused for five minutes, the
room goes back to `auto` by day. After dark it stays closed: it would
close at bedtime anyway, and good morning opens it.

`media_content_type: movie` comes from players that know what they
play, such as Kodi, Plex or Jellyfin. For a TV that doesn't, leave that
condition out: then any programme darkens the room.

### A fire

When a smoke detector goes off, every blind goes to `open`, also the
ones on `manual` or `closed`. Open windows are a way out, and the fire
brigade can see in and get in.

The blinds stay open after the smoke has cleared: the mode stays until
someone sets it back to `auto`. Good morning doesn't do it, since it only
resets `closed` blinds: use the blinds' mode buttons on the dashboard,
or the action `shade_control.set_mode` with `mode: auto` on all of them.
A row would close them again the moment the detector goes quiet.

## What is left to people

- **Saying good night and good morning:** the button, the tag, the voice
  assistant or the alarm on the phone.
- **After a fire alarm:** setting the blinds back to `auto`.

The rest, shading, heat, wind and rain, is the rule list's job.

## Before relying on it

- **The master switch must be on.** While it's off, Shade Control only
  shows what it would do: the modes change, but no blind moves, not even
  for a fire.
- Try each automation once: press the button, tap the tag, say the
  sentences, and start a film. The blinds' Decisions page shows the mode
  as the reason for each target.
- An automation waiting for the end of a film forgets it when Home
  Assistant restarts. The living room then stays closed until good
  morning.
- A fire alarm through Home Assistant is no substitute for a smoke
  detector's own alarm. It only helps once the detector has sounded.
