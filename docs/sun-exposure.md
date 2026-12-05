# With sun_exposure

[sun_exposure](https://github.com/schnidrig/ha-sun_exposure) computes per
window when the sun shines in. Its two binary sensors fit shade_control
directly:

| sun_exposure | shade_control blind setting |
|---|---|
| *Sunshine* (`…_sunshine`: geometry and the weather) | **Shade sensor** |
| *Clear-sky sun* (`…_clear_sky_sun`: geometry only) | **Open delay only while …** |

The effect: when clouds come (sunshine off, the geometry still on), the
blind waits the open delay before opening, so passing clouds don't move it.
When the sun leaves the window (geometry off), it opens at once. That also
covers the moment where *Sunshine* goes off just before *Clear-sky sun*.

When you add blinds, shade_control finds these entities through the entity
registry (unique ids `sun_exposure_<window>_sunshine` and `…_clear_sky_sun`),
matching the window's name to the cover's name, or the only window in the
cover's area. Renamed entity ids don't matter.

Planned in sun_exposure (not yet there): a *Profile angle* sensor (for
"block the sun") and a *Clear-sky open limit* sensor (for "follow open
limit"). shade_control suggests them too once they exist
(`sun_exposure_<window>_profile_angle`, `…_clear_sky_open_limit`).
