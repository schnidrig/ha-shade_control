# Migrating from automations or a blueprint

Many homes control blinds with a helper per blind (an `input_select` with the
mode), an automation or blueprint per blind, scenes that set the helpers,
and a few time-based automations. Here is how those parts map to
shade_control. Adapt the names to yours.

1. **Install** shade_control and add your covers (**Add integration > Shade
   Control** adds several at once; awnings are recognised by their device
   class). Pick the shading season sensor and the wind and rain sensors, if
   you have them.
   - Rain sensors you had among the wind sensors belong in the rain
     sensors: then only awnings and blinds set to *Protect from rain*
     retract in rain ([rain protection](wind-and-season.md#rain-protection)).
   - If your blind controller loses commands sent too quickly, raise the
     **pause between commands** (default 2 s).
   - If it reports presses on the physical remotes, those count as
     [manual overrides](manual-override.md); otherwise only moves from Home
     Assistant do.
2. **Modes:** each blind's mode helper becomes its mode select
   (`select.<blind>_mode`, with `manual`, `open`, `closed`, `shade` and
   `auto`). Scenes that set the helpers become scripts that call
   `shade_control.set_mode`, targeting blinds by entity, area, floor or
   label.
3. **Time-based automations** (close in the evening, keep closed in the
   morning, close early on hot days) become rows in the
   [rule list](rules.md). Automations per blind that check a door or
   window contact, or presence in the room, become one row for every blind:
   give each blind its [window or occupancy sensors](rules.md#window-and-occupancy)
   and use the *Door lockout*, *Night cooling* or *Heat, someone home* recipe.
   Presence at home goes in the controller's occupancy sensors. The recipes cover the usual ones: **Configure >
   Rule list > Add a row from a recipe**, then put in your entities and
   times.
4. **Calendars**, one of:
   - **as rows:** events with a duration, and a row "calendar event '…' is
     running → target" (the *Calendar event running* recipe; one calendar per
     group if events overlap); or
   - **as before:** keep the automation that reacts to the calendar, and let
     it call `shade_control.set_mode` instead of scenes.
5. **Master switch:** what turned the blind automations on and off (a helper,
   a wall switch) now toggles `switch.shade_control_automation`. When it's
   turned on, every blind's target is re-sent.
6. **Turn off** the old automations. Delete the helpers and scenes once
   everything works.

Selecting a mode always re-sends it, even the same one; scenes can't do
that, because Home Assistant skips a select that doesn't change.
