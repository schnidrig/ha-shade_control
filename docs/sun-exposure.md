# With sun_exposure

[sun_exposure](https://github.com/schnidrig/ha-sun_exposure) works out
for each window when the sun shines in. Four of its entities fit
shade_control:

| sun_exposure | shade_control blind setting |
|---|---|
| *Sunshine* | **Sun sensor** |
| *Clear-sky sun* | **Open delay only while …** |
| *Profile angle* | **Profile angle sensor** (block the sun) |
| *Clear-sky open limit* | **Open limit sensor** (follow the open limit) |

Under an awning, sun_exposure also gives *Clear-sky extension* and
*Sunshine* for the awning and *Open limit with awning* for the windows
behind it: see [Awnings](awnings.md).

The effect: when clouds come, the blind waits the open delay before
opening, so passing clouds don't move it. When the sun leaves the window,
it opens at once.

When you add blinds, shade_control picks these for you, from the window
named like the cover or in the cover's area. Check them in each blind's
settings. Disabled entities aren't picked: enable them first.
