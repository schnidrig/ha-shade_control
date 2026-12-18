# Migrating from automations or a blueprint

Many homes control blinds with a mode helper per blind, an automation or
blueprint per blind, scenes that set the helpers, and a few time-based
automations. Here is where each part goes.

1. **Install** shade_control and add your covers (**Add integration >
   Shade Control** adds several at once). Pick the shading season, wind
   and rain sensors, if you have them. If your blind controller loses
   commands sent quickly, raise the **gap between commands**.
2. **Mode helpers** become the blinds' mode selects
   (`select.<blind>_mode`). **Scenes** that set them become scripts that
   call `shade_control.set_mode`.
3. **Time-based automations** (close in the evening, stay closed in the
   morning, close early on hot days) become rows in the
   [rule list](rules.md). Start from the recipes:
   **Configure > Rule list > Add a row from a recipe**. Automations that
   check a door, window or presence become one row for all blinds: give
   each blind its
   [window or occupancy sensors](rules.md#window-and-occupancy).
4. **Calendars**: either a row "calendar event '…' is running → target"
   (the *Calendar event running* recipe), or keep your calendar automation
   and let it call `shade_control.set_mode`.
5. **Master switch:** whatever turned the old automations on and off now
   toggles `switch.shade_control_automation`.
6. **Turn off** the old automations. Delete the helpers and scenes once
   everything works.
