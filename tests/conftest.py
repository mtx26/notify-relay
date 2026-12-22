"""Shared fixtures: a Home Assistant with the mobile app, a real phone and a relay."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.core_config import async_process_ha_core_config
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.notify_relay.const import (
    CONF_PUSH_TOKEN,
    CONF_QUIET,
    CONF_TARGETS,
    CONF_WEBHOOK_ID,
    DOMAIN,
)

INTERNAL_URL = "http://ha.local:8123"
PHONE_PUSH_URL = "https://push.example/send"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable loading custom integrations in all tests."""


@pytest.fixture
async def mobile_app(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The mobile app, with an internal URL for the push URLs.

    Push services are mocked before the setup caches an HTTP session.
    """
    await async_process_ha_core_config(hass, {"internal_url": INTERNAL_URL})
    assert await async_setup_component(hass, "mobile_app", {})
    await hass.async_block_till_done()


async def register_phone(
    hass: HomeAssistant, name: str, push_url: str | None = PHONE_PUSH_URL
) -> str:
    """Register a phone of the mobile app as the app does; return its device id.

    Without a push URL, the phone has local push only (it must be connected to receive).
    """
    app_data: dict[str, Any] = {"push_token": f"token-{name}"}
    if push_url is None:
        app_data["push_websocket_channel"] = True
    else:
        app_data["push_url"] = push_url
    result = await hass.config_entries.flow.async_init(
        "mobile_app",
        context={"source": "registration"},
        data={
            "app_data": app_data,
            "app_id": "io.robbie.HomeAssistant",
            "app_name": "Home Assistant",
            "app_version": "2026.12",
            "device_name": name,
            "manufacturer": "Apple",
            "model": "iPhone",
            "os_name": "iOS",
            "os_version": "26.0",
            "supports_encryption": False,
            "user_id": (await hass.auth.async_create_user("Owner")).id,
            "webhook_id": f"webhook-{name}",
        },
    )
    await hass.async_block_till_done()
    entry: ConfigEntry = result["result"]
    device = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)[0]
    return device.id


@pytest.fixture
async def phone(hass: HomeAssistant, mobile_app: None) -> str:
    """Device id of a real phone, "iPhone Owner"."""
    return await register_phone(hass, "iPhone Owner")


async def add_relay(
    hass: HomeAssistant, targets: list[str], quiet: str | None = None, loaded: bool = True
) -> MockConfigEntry:
    """A relay named "Relay Phone", set up (and loaded, unless told otherwise)."""
    options: dict[str, Any] = {CONF_TARGETS: targets}
    if quiet is not None:
        options[CONF_QUIET] = quiet
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Relay Phone",
        data={CONF_PUSH_TOKEN: "relay-token", CONF_WEBHOOK_ID: "relay-webhook"},
        options=options,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id) is loaded
    await hass.async_block_till_done()
    return entry
