# Changing modes

Each blind has a mode, `select.<blind>_mode`:

| Mode | What the blind does |
|---|---|
| `auto` | The rule list decides: sun, heat, time, presence. |
| `open` / `closed` / `shade` | That position, whatever the sensors say. `shade` uses the blind's shade action, so it still follows the sun. |
| `manual` | Holds: shade_control doesn't move the blind. |

With the [default list](rules.md#the-default-list), a mode set by hand
ranks above your own rows, so an evening or calendar row doesn't overrule
it. Set the blind back to `auto` to let the rules decide again.

## Three ways to change it

- **Dashboard:** put the mode select on a card. Picking a mode re-sends it,
  even the same one.
- **The `shade_control.set_mode` action**, in a script or automation. This
  is the best way for anything you do often. It re-sends, even for the
  same mode, and can target many blinds at once.
- **Scenes:** they work, but they can't force a re-send. Home Assistant
  skips a select that already has the scene's value, so a blind that missed
  a command stays where it is. Use a script instead.

Every way to set a mode also ends a [manual override](manual-override.md).

## The action

```yaml
action: shade_control.set_mode
target:
  entity_id: select.living_room_mode
data:
  mode: closed
```

Target blinds by entity, device, area, floor or label:

```yaml
action: shade_control.set_mode
target:
  floor_id: upstairs
data:
  mode: auto
```

Labels group blinds that don't share an area, for example a *South side*
label for every blind on that side of the house.

| Field | |
|---|---|
| `mode` | `manual`, `open`, `closed`, `shade` or `auto`. Required. |
| `send` | Default `true`: re-send the target now. `false`: send nothing now (see below). |

### Scripts as buttons

Make one script per state of the house, and put the scripts on a dashboard
as buttons:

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
      - action: shade_control.set_mode
        target:
          label_id: bedroom
        data:
          mode: shade
  blinds_day:
    alias: "Blinds: day"
    sequence:
      - action: shade_control.set_mode
        target:
          floor_id: [ground_floor, upstairs]
        data:
          mode: auto
```

The commands go through the send queue, with the
[pause between commands](shade-actions.md#pacing), however many blinds a
script targets.

### Without sending: `send: false`

With `send: false`, the action sets the mode, ends an override and takes
the blind as it is: no command now. The new target counts as sent, so only
a later change of the target is sent.

Use it when a blind is already where the new mode would put it. For
example, an automation sets *Closed* once someone has closed the blind by
hand. Without `send: false`, the blind would get the closed command again,
and the slats would move away from where the person left them.

```yaml
action: shade_control.set_mode
target:
  entity_id: select.living_room_mode
data:
  mode: closed
  send: false
```

## Re-send without changing the mode

`shade_control.resend` (same targets), the blind's re-send button or
`button.shade_control_resend_all` send the current target again. Use them
when a blind missed a command. Some covers can't confirm a command, so a
re-send is the safety net.

## What modes don't change

- **Wind and rain protection** act in every mode, `manual` included
  (default list, rows 1 and 2). A mode set during protection is stored and
  applies when it clears. See [wind and rain](wind-and-season.md).
- **The master switch** off: no blind moves, whatever the mode. Modes can
  still be changed; turned on again, every blind gets its target re-sent.
  See [master switch](wind-and-season.md#master-switch).
- **Position limits** apply in every mode. See
  [position limits](shade-actions.md#position-limits).
