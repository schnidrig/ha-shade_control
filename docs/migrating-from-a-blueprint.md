# Migrating from a blueprint

How the house this was built for moves from the `shader.yaml` blueprint
(10 blinds with 2 input_selects, an automation and scene entries each) to
shade_control. Adapt the names to yours.

1. **Install** shade_control. Set the heat pump's mean outdoor temperature as
   the heat gate (and wind sensors if there are any). Bulk-add the 10 blinds
   from their ESPSomfy covers (`cover.<room>_2`), plus the 4 awnings if wanted:
   the kind comes from their device class. The RFXtrx covers `cover.<room>`
   are no longer used.
   - Measure the pause between commands that ESPSomfy needs (start with 2 s).
   - Optionally create ESPSomfy groups (per floor, "all"; members paired to
     the group address) and add them as group covers.
   - For tilt instead of My: shade action *Lift and tilt* with the wanted
     angle (the blinds must be shade type Blind with tilt type Intégré).
   - Link the physical remotes in ESPSomfy if manual moves should count as
     overrides.
2. **Evening:** add the recipes "Evening, nobody home" (`niemand_zuhause` on
   → closed) and "Evening, someone home" (→ hold), with the sun below −15°.
   Replaces "Storen Frei/Schliessen Am Abend".
3. **05:30:** the recipe "Hot morning" (05:30–09:00 and heat gate allowed →
   closed) as extra rows on Zimmer 1–3. Replaces the 05:30 automation.
   Optionally the workday and weekend morning rows.
4. **Calendar**, one of:
   - **as rows:** turn the point-in-time events (`storen_sonnenmodus_alle`
     07:15 weekdays, `storen_beschatten_eg` 08:00 weekends, …) into events with
     a duration, and add rows "calendar event '…' is running → target" (one
     calendar per group if events overlap); or
   - **as before:** keep the "Storen Kalender" automation, but let it call
     `set_mode`: scripts with the same object ids as the 6 scenes,
     `scene.{{ summary }}` → `script.{{ summary }}`.

   The stray `close_all` event has no scene today: delete it or map it.
5. **Master switch:** the Z-Wave scene switch's double press (node 9) toggles
   `switch.shade_control_automation` instead of
   `input_boolean.storen_automatik_ein_aus`; the LED
   `light.led_storen_automation` follows the switch.
6. Turn off the 10 blueprint automations, "Storen Automatik Ein/Aus" and the
   evening and 05:30 automations. Delete the input_selects and scenes later.

What changes on purpose: the "automation turned on" re-sync now re-sends
every blind (not just Zimmer 1), and selecting a mode always re-sends it.
