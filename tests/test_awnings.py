"""Awnings (docs/awnings.md): following the extension, limits, the
valance, the awning strategy, and the blinds behind an awning."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant

from .conftest import add_cover, blind, blind_of, wait_idle

SUN = "binary_sensor.sun"
EXTENSION = "sensor.extension"
WITH_AWNING = "sensor.limit_with_awning"
LIMIT = "sensor.limit"


def awning(**data):
    """An awning that follows the extension sensor while the sun shines."""
    return blind(
        "cover.awning",
        kind="awning",
        sun_sensor=SUN,
        awning_action="follow_extension",
        extension_sensor=EXTENSION,
        **data,
    )


def window(**data):
    """A blind behind the awning, its lift following the open limit."""
    return blind(
        "cover.b",
        sun_sensor=SUN,
        shade_action="position",
        lift_mode="open_limit",
        open_limit_sensor=LIMIT,
        open_limit_awning_sensor=WITH_AWNING,
        shaded_by=["cover.awning"],
        **data,
    )


def positions(covers, entity_id: str) -> list[int]:
    return [
        c.data["position"]
        for c in covers.calls
        if c.entity_id == entity_id and c.service == "set_cover_position"
    ]


def inputs(hass: HomeAssistant, extension="42", limit="30", with_awning="80"):
    add_cover(hass, "cover.awning", "closed", device_class="awning", current_position=0)
    add_cover(hass, "cover.b")
    hass.states.async_set(SUN, "on")
    hass.states.async_set(EXTENSION, extension)
    hass.states.async_set(LIMIT, limit)
    hass.states.async_set(WITH_AWNING, with_awning)
    hass.states.async_set("binary_sensor.home", "on")


async def test_follow_the_extension(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Rounded up (further out); out at any change, in only by the minimum
    change; the furthest-out limit."""
    inputs(hass)
    entry = await setup(
        {"lift_change": 5, "lift_interval": 0},
        [awning(furthest_out=80)],
    )
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    hass.states.async_set(EXTENSION, "46")  # out: any change
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [50]
    covers.clear()
    hass.states.async_set(EXTENSION, "47")  # the same step
    await wait_idle(hass, entry)
    assert covers.calls == []
    hass.states.async_set(EXTENSION, "42")  # in by a step
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    hass.states.async_set(EXTENSION, "95")  # the limit
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [80]
    covers.clear()
    hass.states.async_set(SUN, "off")  # no sun: in
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert covers.simple() == [("close_cover", "cover.awning")]


async def test_extension_unknown_takes_the_fixed_position(
    hass: HomeAssistant, covers, setup
) -> None:
    inputs(hass, extension="unknown")
    await setup({"awning_position": 60}, [awning()])
    assert positions(covers, "cover.awning") == [60]


async def test_moved_out_too_far_is_sent_back(
    hass: HomeAssistant, covers, setup
) -> None:
    inputs(hass)
    hass.states.async_set(SUN, "off")
    entry = await setup({}, [awning(furthest_out=70)])
    covers.clear()
    hass.states.async_set(  # a remote press, still going
        "cover.awning",
        "opening",
        {"supported_features": 15, "current_position": 90, "device_class": "awning"},
        context=Context(user_id="someone"),
    )
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [70]


async def test_valance_follows_and_comes_up_first(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    inputs(hass)
    add_cover(hass, "cover.valance", "open", device_class="awning")
    hass.states.async_set("sensor.valance", "30")
    entry = await setup(
        {"lift_change": 5},
        [awning(valance_cover="cover.valance", valance_sensor="sensor.valance")],
    )
    # Out first, then the valance 30 % down (position 70)
    assert covers.simple() == [
        ("set_cover_position", "cover.awning"),
        ("set_cover_position", "cover.valance"),
    ]
    assert positions(covers, "cover.valance") == [70]
    covers.clear()
    hass.states.async_set("sensor.valance", "50")
    await wait_idle(hass, entry)
    assert positions(covers, "cover.valance") == [50]
    covers.clear()
    hass.states.async_set(SUN, "off")
    freezer.tick(timedelta(minutes=16))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    # Up before the awning comes in
    assert covers.simple() == [
        ("set_cover_position", "cover.valance"),
        ("close_cover", "cover.awning"),
    ]
    assert positions(covers, "cover.valance") == [100]


async def test_strategy_auto_rows(hass: HomeAssistant, covers, setup) -> None:
    """The default strategy rows: nobody home → blinds only (the awning comes
    in), otherwise awnings first; the select shows auto and its choice."""
    inputs(hass)
    entry = await setup(
        {"occupancy_sensors": ["binary_sensor.home"]}, [awning(), window()]
    )
    select = hass.states.get("select.awning_awning_strategy")
    assert select.state == "auto"
    assert select.attributes["strategy"] == "awnings_first"
    assert select.attributes["row"] == "Otherwise awnings first"
    assert positions(covers, "cover.awning") == [45]
    # Behind it, the blind follows the open limit with the awning
    assert positions(covers, "cover.b") == [80]
    covers.clear()

    hass.states.async_set("binary_sensor.home", "off")
    await wait_idle(hass, entry)
    select = hass.states.get("select.awning_awning_strategy")
    assert select.attributes["strategy"] == "blinds_only"
    assert ("close_cover", "cover.awning") in covers.simple()
    # The blind follows the open limit without the awning, at once
    assert positions(covers, "cover.b") == [30]
    target = hass.states.get("sensor.awning_target")
    assert target.attributes["rule"] == "8. Awning strategy: blinds only"


async def test_strategy_chosen_by_hand(hass: HomeAssistant, covers, setup) -> None:
    """Chosen by hand it wins over the rows; by hand, shade_control leaves
    the awning alone; both: the blind ignores the awning."""
    inputs(hass)
    entry = await setup({}, [awning(), window()])
    covers.clear()
    await hass.services.async_call(
        "shade_control",
        "set_awning_strategy",
        {"strategy": "both"},
        target={"entity_id": "select.awning_awning_strategy"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert hass.states.get("select.awning_awning_strategy").state == "both"
    assert blind_of(entry, "cover.b").blind_strategy() == "both"
    assert positions(covers, "cover.b") == [30]
    covers.clear()

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": "select.awning_awning_strategy", "option": "by_hand"},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert "cover.awning" not in {c.entity_id for c in covers.calls}
    assert hass.states.get("sensor.awning_target").state == "hold"
    assert positions(covers, "cover.b") == [80]
    covers.clear()
    hass.states.async_set(EXTENSION, "90")
    await wait_idle(hass, entry)
    assert covers.calls == []  # the awning stays where it is

    # The action on a whole area or on a blind's mode select does nothing
    # to the modes, and set_mode leaves the strategy alone
    await hass.services.async_call(
        "shade_control",
        "set_mode",
        {"mode": "auto"},
        target={"entity_id": ["select.awning_awning_strategy", "select.b_mode"]},
        blocking=True,
    )
    await wait_idle(hass, entry)
    assert hass.states.get("select.awning_awning_strategy").state == "by_hand"


async def test_blind_waits_for_its_awning(hass: HomeAssistant, covers, setup) -> None:
    """While its awning moves, a blind that follows the open limit with the
    awning holds; once the awning has stopped, it follows."""
    inputs(hass)
    entry = await setup({}, [awning(), window()])
    awning_blind = blind_of(entry, "cover.awning")
    b = blind_of(entry, "cover.b")
    covers.clear()
    hass.states.async_set(
        "cover.awning",
        "opening",
        {"supported_features": 15, "current_position": 20, "device_class": "awning"},
    )
    await wait_idle(hass, entry)
    hass.states.async_set(WITH_AWNING, "60")
    await wait_idle(hass, entry)
    assert b.awning_busy
    assert positions(covers, "cover.b") == []
    hass.states.async_set(
        "cover.awning",
        "open",
        {"supported_features": 15, "current_position": 45, "device_class": "awning"},
    )
    await wait_idle(hass, entry)
    assert not b.awning_busy
    assert positions(covers, "cover.b") == [60]
    assert awning_blind.strategy == "awnings_first"


async def test_without_awnings_nothing_changes(
    hass: HomeAssistant, covers, setup
) -> None:
    """A blind without awning settings: no strategy select, no strategy."""
    inputs(hass)
    entry = await setup(
        {},
        [
            blind(
                "cover.b",
                sun_sensor=SUN,
                shade_action="position",
                lift_mode="open_limit",
                open_limit_sensor=LIMIT,
            )
        ],
    )
    assert hass.states.get("select.b_awning_strategy") is None
    assert blind_of(entry, "cover.b").blind_strategy() is None
    assert positions(covers, "cover.b") == [30]


# --- forms -----------------------------------------------------------------


async def test_suggestions_from_sun_exposure(hass: HomeAssistant) -> None:
    """An awning: sun_exposure's extension sensor that names its cover, and
    the valance's. A window under an awning: its open limit with awning and
    the awnings' covers."""
    from custom_components.shade_control.config_flow import suggest
    from homeassistant.helpers import entity_registry as er

    reg = er.async_get(hass)
    add_cover(hass, "cover.terrace", device_class="awning")
    extension = reg.async_get_or_create(
        "sensor", "sun_exposure", "awning_abc_clear_sky_extension"
    ).entity_id
    valance = reg.async_get_or_create(
        "sensor", "sun_exposure", "awning_abc_clear_sky_valance"
    ).entity_id
    hass.states.async_set(
        extension, "40", {"cover": "cover.terrace", "valance_cover": "cover.valance"}
    )
    s = suggest(hass, "cover.terrace")
    assert s["kind"] == "awning"
    assert s["extension_sensor"] == extension
    assert (s["valance_sensor"], s["valance_cover"]) == (valance, "cover.valance")

    ent = reg.async_get_or_create("cover", "demo", "living_room_2")
    reg.async_update_entity(ent.entity_id, original_name="Living Room")
    add_cover(hass, ent.entity_id, friendly_name="Living Room")
    with_awning = reg.async_get_or_create(
        "sensor", "sun_exposure", "sun_exposure_Living Room_open_limit_with_awning"
    ).entity_id
    reg.async_get_or_create(
        "sensor", "sun_exposure", "sun_exposure_Living Room_clear_sky_open_limit"
    )
    hass.states.async_set(with_awning, "80", {"awning_covers": ["cover.terrace"]})
    s = suggest(hass, ent.entity_id)
    assert s["open_limit_awning_sensor"] == with_awning
    assert s["shaded_by"] == ["cover.terrace"]


async def test_awning_form_and_strategy_rows(
    hass: HomeAssistant, covers, setup
) -> None:
    """The awning's own settings in its values step; the controller's
    strategy rows only once there is an awning."""
    from homeassistant.config_entries import SOURCE_USER
    from homeassistant.data_entry_flow import FlowResultType

    from .conftest import nest

    inputs(hass)
    entry = await setup({}, [window()])
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert "awnings" not in r["menu_options"]  # an add-on: no awning yet

    r = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"), context={"source": SOURCE_USER}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"cover": "cover.awning"}
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], nest(r, {"cover": "cover.awning", "kind": "awning"})
    )
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {"awning_action": "follow_extension", "manual_override": "default"},
    )
    assert r["step_id"] == "values"
    bad = {"strategy_rows": [{"target": "nonsense"}]}
    r2 = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"awning_section": bad, "override": {}}
    )
    assert r2["errors"] == {"base": "invalid_blind"}
    rows = [{"name": "Always both", "target": "both"}]
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"],
        {
            "awning_section": {
                "extension_sensor": EXTENSION,
                "furthest_out": 80.0,
                "strategy_rows": rows,
            },
            "override": {},
        },
    )
    assert r["type"] is FlowResultType.MENU
    r = await hass.config_entries.subentries.async_configure(
        r["flow_id"], {"next_step_id": "save"}
    )
    await wait_idle(hass, entry)
    data = next(
        s.data for s in entry.subentries.values() if s.data["cover"] == "cover.awning"
    )
    assert data["extension_sensor"] == EXTENSION
    assert data["furthest_out"] == 80
    assert data["strategy_rows"] == rows
    assert "shaded_by" not in data
    assert blind_of(entry, "cover.awning").strategy == "both"

    # The controller's rows, now that there is an awning
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert "awnings" in r["menu_options"]
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"next_step_id": "awnings"}
    )
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"strategy_rows": [{"target": "sometimes"}]}
    )
    assert r["errors"] == {"base": "invalid_strategy_rows"}
    r = await hass.config_entries.options.async_configure(
        r["flow_id"],
        {"strategy_rows": [{"blind_conditions": ["hot"], "target": "both"}]},
    )
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"next_step_id": "save"}
    )
    await wait_idle(hass, entry)
    assert entry.options["strategy_rows"] == [
        {"blind_conditions": ["hot"], "target": "both"}
    ]


# --- dry after rain --------------------------------------------------------

RAIN = "binary_sensor.rain"
WIND = "binary_sensor.wind"


async def _rain(hass, entry, on: bool) -> None:
    hass.states.async_set(RAIN, "on" if on else "off")
    await wait_idle(hass, entry)


async def test_dry_after_rain(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    """Taken in wet: once the rain has ended (and the hold time), fully out
    for the minutes set, then back to its target."""
    inputs(hass)
    hass.states.async_set(RAIN, "off")
    entry = await setup(
        {"rain_sensors": [RAIN], "rain_hold": 0}, [awning(dry_after_rain=30)]
    )
    awning_blind = blind_of(entry, "cover.awning")
    assert positions(covers, "cover.awning") == [45]
    covers.clear()
    await _rain(hass, entry, True)
    assert covers.simple() == [("close_cover", "cover.awning")]
    assert awning_blind.wet
    covers.clear()
    await _rain(hass, entry, False)
    assert covers.simple() == [("open_cover", "cover.awning")]  # fully out
    assert hass.states.get("sensor.awning_target").attributes["rule"] == (
        "7. Dry after rain"
    )
    covers.clear()
    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass)
    await wait_idle(hass, entry)
    assert positions(covers, "cover.awning") == [45]  # the sun row again
    assert not awning_blind.wet


async def test_no_drying_when_it_was_in_or_windy(
    hass: HomeAssistant, covers, setup, freezer: FrozenDateTimeFactory
) -> None:
    inputs(hass)
    hass.states.async_set(SUN, "off")
    hass.states.async_set(RAIN, "off")
    hass.states.async_set(WIND, "off")
    entry = await setup(
        {
            "rain_sensors": [RAIN],
            "rain_hold": 0,
            "wind_sensors": [WIND],
            "wind_hold": 0,
        },
        [awning(dry_after_rain=30)],
    )
    awning_blind = blind_of(entry, "cover.awning")
    # In when the rain came: dry
    await _rain(hass, entry, True)
    assert not awning_blind.wet
    await _rain(hass, entry, False)
    assert not awning_blind.drying()

    # Out when the rain came, windy when it ended: waits for calm
    add_cover(hass, "cover.awning", "open", device_class="awning", current_position=60)
    await _rain(hass, entry, True)
    assert awning_blind.wet
    hass.states.async_set(WIND, "on")
    await wait_idle(hass, entry)
    await _rain(hass, entry, False)
    assert not awning_blind.drying()
    covers.clear()
    hass.states.async_set(WIND, "off")
    await wait_idle(hass, entry)
    assert awning_blind.drying()
    assert ("open_cover", "cover.awning") in covers.simple()
