# Changing modes

Each blind has a mode, `select.<blind>_mode`:

| Mode | What the blind does |
|---|---|
| `auto` | The rule list decides: sun, heat, time, presence. |
| `open` / `closed` / `shade` | That position, whatever the sensors say. |
| `manual` | shade_control doesn't move the blind. |

A mode set by hand wins over your own rows (night, calendar, …). Set the
blind back to `auto` to let the rules decide again. Setting a mode also
ends a [manual override](manual-override.md).

An awning's modes are labelled *By hand*, *In*, *Out* and *Auto*. A
blind behind an awning has the switch [*Ignore the
awning*](awnings.md#blinds-behind-an-awning).

## Three ways to change it

- **Dashboard:** put the mode select on a card.
- **The `shade_control.set_mode` action**, in a script or automation: the
  best way for anything you do often.
- **Scenes:** they work, but they can't send a command again to a blind
  that missed it. Use a script instead.

## The action

```yaml
action: shade_control.set_mode
target:
  floor_id: upstairs
data:
  mode: auto
```

Target blinds by entity, device, area, floor or label.

| Field | |
|---|---|
| `mode` | `manual`, `open`, `closed`, `shade` or `auto`. |
| `send` | Default `true`. `false`: change the mode without moving the blind (see below). |

### Scripts as buttons

Make one script per state of the house, and put them on a dashboard:

```yaml
script:
  blinds_evening:
    alias: "Blinds: evening"
    sequence:
      - action: shade_control.set_mode
        target:
          floor_id: ground_floor
        data:
          mode: closed
  blinds_day:
    alias: "Blinds: day"
    sequence:
      - action: shade_control.set_mode
        target:
          floor_id: [ground_floor, upstairs]
        data:
          mode: auto
```

### Without sending: `send: false`

Use it when a blind is already where the new mode would put it. For
example, an automation sets *Closed* once someone has closed the blind by
hand: with `send: false`, the slats stay where the person left them.

```yaml
action: shade_control.set_mode
target:
  entity_id: select.living_room_mode
data:
  mode: closed
  send: false
```

## Re-send

`shade_control.resend`, the blind's re-send button or
`button.shade_control_resend_all` send the current target again, for a
blind that missed a command.

## What modes don't change

- **Wind and rain protection** act in every mode.
- **The master switch** off: no blind moves, whatever the mode.
- **Position limits** apply in every mode.

![The top of the Guest Room's Decisions page in a storm: "Guest Room: why Protected?". Row 1, Wind protection, is marked and active, with the target Protected. Rows 2 to 6 are greyed out as not checked, among them row 5 "Mode is manual" with the target Hold.](modes-wind-protection.png)

*The Guest Room is on `manual`, but in a storm row 1, wind protection,
comes first: the mode row below it isn't even checked.*
