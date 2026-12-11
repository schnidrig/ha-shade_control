"""The translation files: complete, the same in every language, and the
recipes' names and example texts."""

import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.shade_control.const import (
    AWNING_ACTIONS,
    BLIND_ACTIONS,
    DOMAIN,
)
from custom_components.shade_control.rules import RECIPES
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import add_cover, blind

FOLDER = Path(__file__).parent.parent / "custom_components/shade_control/translations"
LANGUAGES = ["en", "de"]


def _load(language: str) -> dict:
    return json.loads((FOLDER / f"{language}.json").read_text())


def _keys(tree: dict, prefix: str = "") -> set[str]:
    keys = set()
    for key, value in tree.items():
        path = f"{prefix}.{key}" if prefix else key
        keys |= _keys(value, path) if isinstance(value, dict) else {path}
    return keys


def test_languages_have_the_same_keys() -> None:
    """German has every text English has, and no others."""
    assert _keys(_load("de")) == _keys(_load("en"))


@pytest.mark.parametrize("language", LANGUAGES)
def test_selector_options_and_recipes(language: str) -> None:
    """Every action and recipe has a label, and every recipe a name."""
    selector = _load(language)["selector"]
    assert set(selector["shade_action"]["options"]) == set(BLIND_ACTIONS)
    # "default": a blind follows the controller
    assert set(selector["awning_action"]["options"]) == {*AWNING_ACTIONS, "default"}
    assert set(selector["recipe"]["options"]) == {*RECIPES, "back"}
    assert set(selector["recipe_name"]["options"]) == set(RECIPES)
    assert selector["recipe_example"]["options"]["calendar_event"]


async def test_recipe_row_named_in_the_users_language(hass: HomeAssistant) -> None:
    """A row added from a recipe gets its name, and the calendar event's
    title, in Home Assistant's language."""
    hass.config.language = "de"
    entry = MockConfigEntry(domain=DOMAIN, title="Shade control", options={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "rules"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"next_step_id": "rule_recipe"}
    )
    flow = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"recipe": "calendar"}
    )
    assert flow["step_id"] == "rule_form"
    handler = hass.config_entries.options._progress[flow["flow_id"]]
    draft = handler._draft
    assert draft["name"] == "Kalendereintrag läuft"
    assert draft["conditions"][1]["state"] == "Beschatten"
    assert draft["conditions"][0]["entity_id"] == "calendar.blinds"


@pytest.mark.parametrize("language", LANGUAGES)
def test_awning_labels_cover_every_state(language: str) -> None:
    """An awning's mode and target have a label for every state a blind's
    have."""
    entity = _load(language)["entity"]
    assert set(entity["select"]["awning_mode"]["state"]) == set(
        entity["select"]["mode"]["state"]
    )
    assert set(entity["sensor"]["awning_target"]["state"]) == set(
        entity["sensor"]["target"]["state"]
    )


async def test_awnings_say_in_and_out(hass: HomeAssistant, covers, setup) -> None:
    """An awning's mode select and target sensor use the awning labels; the
    entity IDs and states stay those of a blind."""
    add_cover(hass, "cover.b")
    add_cover(hass, "cover.a", device_class="awning")
    await setup({}, [blind("cover.b"), blind("cover.a", kind="awning")])
    registry = er.async_get(hass)
    assert registry.async_get("select.b_mode").translation_key == "mode"
    assert registry.async_get("sensor.b_target").translation_key == "target"
    assert registry.async_get("select.a_mode").translation_key == "awning_mode"
    assert registry.async_get("sensor.a_target").translation_key == "awning_target"
    assert hass.states.get("select.a_mode").state == "auto"
