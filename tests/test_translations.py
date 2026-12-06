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
    assert set(selector["recipe"]["options"]) == {*RECIPES, "__back__"}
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
