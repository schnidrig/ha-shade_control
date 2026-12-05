# With sun_exposure

[sun_exposure](https://github.com/schnidrig/ha-sun_exposure) computes per
window when the sun shines in. Four of its entities fit shade_control
directly:

| sun_exposure | shade_control blind setting |
|---|---|
| *Sunshine* (`…_sunshine`: geometry and the weather) | **Shade sensor** |
| *Clear-sky sun* (`…_clear_sky_sun`: geometry only) | **Open delay only while …** |
| *Profile angle* (`…_profile_angle`) | **Profile-angle sensor** (block the sun) |
| *Clear-sky open limit* (`…_clear_sky_open_limit`) | **Open-limit sensor** (follow the open limit) |

The effect: when clouds come (sunshine off, the geometry still on), the
blind waits the open delay before opening, so passing clouds don't move it.
When the sun leaves the window (geometry off), it opens at once. That also
covers the moment where *Sunshine* goes off just before *Clear-sky sun*.

When you add blinds, one at a time or several at once, shade_control
preselects all four, found through the entity registry (unique ids
`sun_exposure_<window>_<entity>`), so renamed entity ids don't matter. It
picks the window:

1. named like the cover;
2. else the one whose name is part of the cover's ("Dining room awning"
   finds "Dining room"; the longest wins, and two of the same length match
   nothing);
3. else the only window in the cover's area.

Disabled entities aren't suggested: they never have a value. Enable them
first. The profile angle and open limit need a sun_exposure release that
has them, and the open limit needs the window's heights to be useful. Choosing a
shade action that follows the open limit or blocks the sun is up to you; the
sensors are ready when you do.
