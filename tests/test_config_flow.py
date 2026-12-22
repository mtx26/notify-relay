"""Creating a relay and editing its rules."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr

from custom_components.notify_relay.const import (
    CONF_PUSH_TOKEN,
    CONF_QUIET,
    CONF_TARGETS,
    CONF_WEBHOOK_ID,
    DOMAIN,
)

from .conftest import add_relay

QUIET = "{{ is_state('input_boolean.night', 'on') }}"


async def test_create_relay(hass: HomeAssistant, phone: str) -> None:
    """A relay keeps its name, secrets of its own, its output phones and quiet condition."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": " Home Phone ", CONF_TARGETS: [phone], CONF_QUIET: QUIET}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home Phone"
    assert result["options"] == {CONF_TARGETS: [phone], CONF_QUIET: QUIET}
    assert len(result["data"][CONF_PUSH_TOKEN]) == 64
    assert result["data"][CONF_PUSH_TOKEN] != result["data"][CONF_WEBHOOK_ID]
    assert hass.services.has_service("notify", "mobile_app_home_phone")


@pytest.mark.parametrize(
    ("user_input", "errors"),
    [
        ({"name": "Home Phone", CONF_TARGETS: []}, {CONF_TARGETS: "no_target"}),
        # The notify service of the existing phone would be shared.
        ({"name": "iphone owner"}, {"name": "name_exists"}),
        ({"name": "!!"}, {"name": "name_exists"}),
    ],
)
async def test_create_relay_errors(
    hass: HomeAssistant, phone: str, user_input: dict[str, Any], errors: dict[str, str]
) -> None:
    """Invalid settings are refused, field by field."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TARGETS: [phone], **user_input}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors


async def test_edit_rules(hass: HomeAssistant, phone: str) -> None:
    """Options replace the output phones; an empty quiet condition removes it."""
    entry = await add_relay(hass, [phone], quiet=QUIET)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TARGETS: [phone], CONF_QUIET: ""}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_TARGETS: [phone]}


def relay_device(hass: HomeAssistant, name: str) -> str:
    """Device id of a relay's phone."""
    registration = next(
        e for e in hass.config_entries.async_entries("mobile_app") if e.title == name
    )
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), registration.entry_id)
    return device.id


@pytest.mark.parametrize("target", ["Relay Phone", "Other Relay"])
async def test_relay_cannot_target_a_relay(hass: HomeAssistant, phone: str, target: str) -> None:
    """A relay forwarding to itself or to another relay could loop: only real phones."""
    entry = await add_relay(hass, [phone])
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Other Relay", CONF_TARGETS: [phone]}
    )
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TARGETS: [phone, relay_device(hass, target)]}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TARGETS: "relay_target"}


async def test_new_relay_cannot_target_a_relay(hass: HomeAssistant, phone: str) -> None:
    """At creation too, another relay's phone is refused."""
    await add_relay(hass, [phone])

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Other Relay", CONF_TARGETS: [phone, relay_device(hass, "Relay Phone")]},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TARGETS: "relay_target"}
