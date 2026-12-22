"""The relay's phone, its push URL and its rules."""

from __future__ import annotations

import asyncio
import logging
from http import HTTPStatus
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.core_config import async_process_ha_core_config
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.notify_relay.const import CONF_USER_ID

from .conftest import INTERNAL_URL, PHONE_PUSH_URL, add_relay, register_phone

RELAY_PUSH = "/api/notify_relay/push/{}"
OTHER_PUSH_URL = "https://push.example/other"


def relay_phone(hass: HomeAssistant) -> Any:
    """The mobile_app entry of the relay's phone."""
    return next(
        entry
        for entry in hass.config_entries.async_entries("mobile_app")
        if entry.data["webhook_id"] == "relay-webhook"
    )


def sent(aioclient_mock: AiohttpClientMocker, url: str) -> list[dict[str, Any]]:
    """Bodies the mobile app posted to a push URL."""
    return [call[2] for call in aioclient_mock.mock_calls if str(call[1]) == url]


def relay_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Warnings the relay itself logged."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == "custom_components.notify_relay" and record.levelno == logging.WARNING
    ]


async def test_relay_is_a_phone_of_the_mobile_app(hass: HomeAssistant, phone: str) -> None:
    """The relay registers a phone, with its own push URL, a local user and no person."""
    entry = await add_relay(hass, [phone])

    registration = relay_phone(hass).data
    assert registration["device_name"] == "Relay Phone"
    assert registration["app_data"] == {
        "push_token": "relay-token",
        "push_url": INTERNAL_URL + RELAY_PUSH.format(entry.entry_id),
    }
    assert hass.services.has_service("notify", "mobile_app_relay_phone")
    user = await hass.auth.async_get_user(entry.data[CONF_USER_ID])
    assert user is not None
    assert user.system_generated
    assert user.local_only


async def test_setup_waits_for_an_internal_url(hass: HomeAssistant, phone: str) -> None:
    """Without an internal URL, the phone would have no push URL: setup is retried later."""
    hass.config.internal_url = None
    hass.config.api = None

    entry = await add_relay(hass, [phone], loaded=False)

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_again_keeps_the_phone_and_follows_the_url(
    hass: HomeAssistant, phone: str
) -> None:
    """A reload registers no second phone; a new internal URL updates the push URL."""
    entry = await add_relay(hass, [phone])
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert relay_phone(hass).data["app_data"]["push_url"].startswith(INTERNAL_URL)
    await async_process_ha_core_config(hass, {"internal_url": "http://192.168.1.2:8123"})

    assert await hass.config_entries.async_reload(entry.entry_id)

    phones = [
        e
        for e in hass.config_entries.async_entries("mobile_app")
        if e.data["webhook_id"] == "relay-webhook"
    ]
    assert len(phones) == 1
    assert phones[0].data["app_data"]["push_url"] == (
        "http://192.168.1.2:8123" + RELAY_PUSH.format(entry.entry_id)
    )


async def test_removing_the_relay_removes_its_phone_and_user(
    hass: HomeAssistant, phone: str
) -> None:
    """Nothing of the relay stays behind."""
    entry = await add_relay(hass, [phone])
    user_id = entry.data[CONF_USER_ID]

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert not any(
        e.data["webhook_id"] == "relay-webhook"
        for e in hass.config_entries.async_entries("mobile_app")
    )
    assert await hass.auth.async_get_user(user_id) is None


@pytest.mark.parametrize("user_removed", [False, True])
async def test_phone_registered_again_keeps_one_user(
    hass: HomeAssistant, phone: str, user_removed: bool
) -> None:
    """A phone removed from the mobile app comes back with the relay's user, never a second one."""
    entry = await add_relay(hass, [phone])
    user_id = entry.data[CONF_USER_ID]
    assert await hass.config_entries.async_remove(relay_phone(hass).entry_id)
    if user_removed:
        user = await hass.auth.async_get_user(user_id)
        assert user is not None
        await hass.auth.async_remove_user(user)

    assert await hass.config_entries.async_reload(entry.entry_id)

    assert relay_phone(hass).data["user_id"] == entry.data[CONF_USER_ID]
    assert (entry.data[CONF_USER_ID] == user_id) is not user_removed
    users = [user.name for user in await hass.auth.async_get_users() if user.system_generated]
    assert users.count("Notify Relay: Relay Phone") == 1


async def test_notification_goes_through_the_relay_to_the_phones(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Sent to the relay, a notification reaches each output phone unchanged."""
    other = await register_phone(hass, "Android Other", OTHER_PUSH_URL)
    aioclient_mock.post(PHONE_PUSH_URL, status=201, json={})
    aioclient_mock.post(OTHER_PUSH_URL, status=201, json={})
    entry = await add_relay(hass, [phone, other])
    data = {"group": "camera", "tag": "door", "push": {"interruption-level": "active"}}

    # The mobile app posts to the relay's push URL (mocked here: replayed to the view).
    relay_url = INTERNAL_URL + RELAY_PUSH.format(entry.entry_id)
    aioclient_mock.post(relay_url, status=201, json={})
    await hass.services.async_call(
        "notify",
        "mobile_app_relay_phone",
        {"title": "Door", "message": "Someone", "data": data},
        blocking=True,
    )
    [body] = sent(aioclient_mock, relay_url)
    assert body["push_token"] == "relay-token"

    client = await hass_client_no_auth()
    response = await client.post(RELAY_PUSH.format(entry.entry_id), json=body)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert response.status == HTTPStatus.CREATED
    assert await response.json() == {}
    for url in (PHONE_PUSH_URL, OTHER_PUSH_URL):
        [forwarded] = sent(aioclient_mock, url)
        assert forwarded["title"] == "Door"
        assert forwarded["message"] == "Someone"
        assert forwarded["data"] == data


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        # Any level, sound and critical alert included, becomes passive and silent.
        (
            {"tag": "door", "push": {"interruption-level": "critical", "sound": {"critical": 1}}},
            {"tag": "door", "push": {"interruption-level": "passive"}},
        ),
        (
            {"push": {"interruption-level": "time-sensitive"}},
            {"push": {"interruption-level": "passive"}},
        ),
        (None, {"push": {"interruption-level": "passive"}}),
    ],
)
async def test_quiet_condition_silences(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    data: dict[str, Any] | None,
    expected: dict[str, Any],
) -> None:
    """While the quiet condition holds, every notification arrives without sound."""
    aioclient_mock.post(PHONE_PUSH_URL, status=201, json={})
    hass.states.async_set("input_boolean.night", "on")
    entry = await add_relay(hass, [phone], quiet="{{ is_state('input_boolean.night', 'on') }}")
    body: dict[str, Any] = {"message": "Hi", "push_token": "relay-token"}
    if data is not None:
        body["data"] = data

    client = await hass_client_no_auth()
    response = await client.post(RELAY_PUSH.format(entry.entry_id), json=body)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert response.status == HTTPStatus.CREATED
    [forwarded] = sent(aioclient_mock, PHONE_PUSH_URL)
    assert forwarded["data"] == expected


@pytest.mark.parametrize(
    ("night", "quiet"),
    [
        ("off", "{{ is_state('input_boolean.night', 'on') }}"),  # condition false
        ("on", "{{ states('input_boolean.night') | bad_filter }}"),  # broken condition
        ("on", None),  # no condition
    ],
)
async def test_notification_rings_unless_quiet(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    night: str,
    quiet: str | None,
) -> None:
    """Outside the quiet condition (or without a working one), nothing changes."""
    aioclient_mock.post(PHONE_PUSH_URL, status=201, json={})
    hass.states.async_set("input_boolean.night", night)
    entry = await add_relay(hass, [phone], quiet=quiet)
    data = {"push": {"interruption-level": "time-sensitive", "sound": "default"}}

    client = await hass_client_no_auth()
    response = await client.post(
        RELAY_PUSH.format(entry.entry_id),
        json={"message": "Hi", "data": data, "push_token": "relay-token"},
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert response.status == HTTPStatus.CREATED
    [forwarded] = sent(aioclient_mock, PHONE_PUSH_URL)
    assert forwarded["data"] == data


async def test_slow_phone_holds_back_no_other(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The relay answers at once: a phone whose push service hangs delays only itself.

    The mobile app gives up on the relay after 10 s, and the request is then cancelled.
    """
    release, delivered = asyncio.Event(), asyncio.Event()

    async def hang(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        await release.wait()
        return AiohttpClientMockResponse(method, url, HTTPStatus.CREATED, json={})

    async def deliver(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        delivered.set()
        return AiohttpClientMockResponse(method, url, HTTPStatus.CREATED, json={})

    other = await register_phone(hass, "Android Other", OTHER_PUSH_URL)
    aioclient_mock.post(PHONE_PUSH_URL, side_effect=hang)
    aioclient_mock.post(OTHER_PUSH_URL, side_effect=deliver)
    entry = await add_relay(hass, [phone, other])

    client = await hass_client_no_auth()
    async with asyncio.timeout(5):
        response = await client.post(
            RELAY_PUSH.format(entry.entry_id), json={"message": "Hi", "push_token": "relay-token"}
        )
        await delivered.wait()

    assert response.status == HTTPStatus.CREATED
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert sent(aioclient_mock, PHONE_PUSH_URL)


async def test_offline_phone_stops_no_other(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A local-push-only phone that is offline fails alone, logged with its name."""
    offline = await register_phone(hass, "iPad Offline", push_url=None)
    aioclient_mock.post(PHONE_PUSH_URL, status=201, json={})
    entry = await add_relay(hass, [offline, phone])

    client = await hass_client_no_auth()
    response = await client.post(
        RELAY_PUSH.format(entry.entry_id), json={"message": "Hi", "push_token": "relay-token"}
    )
    await hass.async_block_till_done(wait_background_tasks=True)

    assert response.status == HTTPStatus.CREATED
    [forwarded] = sent(aioclient_mock, PHONE_PUSH_URL)
    assert forwarded["message"] == "Hi"
    [warning] = relay_warnings(caplog)
    assert warning.startswith("Relay Phone: could not forward to mobile_app_ipad_offline: ")


@pytest.mark.parametrize(
    ("path", "body", "loaded", "reason"),
    [
        (None, {"message": "Hi", "push_token": "wrong-secret"}, True, "wrong push token"),
        (None, {"message": "Hi"}, True, "wrong push token"),
        (None, ["not", "an", "object"], True, "wrong push token"),
        (None, {"message": "Hi", "push_token": "relay-token"}, False, "relay not loaded"),
        ("unknown", {"message": "Hi", "push_token": "relay-token"}, True, "unknown relay"),
    ],
)
async def test_push_url_refuses_strangers(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    path: str | None,
    body: Any,
    loaded: bool,
    reason: str,
) -> None:
    """Without the relay's token, nothing is forwarded; the refusal is logged, the token never."""
    entry = await add_relay(hass, [phone])
    if not loaded:
        assert await hass.config_entries.async_unload(entry.entry_id)

    client = await hass_client_no_auth()
    response = await client.post(RELAY_PUSH.format(path or entry.entry_id), json=body)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert response.status == HTTPStatus.UNAUTHORIZED
    assert not sent(aioclient_mock, PHONE_PUSH_URL)
    [warning] = relay_warnings(caplog)
    assert warning == f"Notification refused (401) for relay {path or entry.entry_id!r}: {reason}"
    assert "secret" not in caplog.text
    assert "relay-token" not in caplog.text


async def test_push_url_refuses_invalid_json(
    hass: HomeAssistant, phone: str, hass_client_no_auth: ClientSessionGenerator
) -> None:
    """A body that is not JSON is a bad request."""
    entry = await add_relay(hass, [phone])

    client = await hass_client_no_auth()
    response = await client.post(RELAY_PUSH.format(entry.entry_id), data=b"{")

    assert response.status == HTTPStatus.BAD_REQUEST


async def test_relay_without_output_phone_fails(
    hass: HomeAssistant,
    phone: str,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """A removed output phone is skipped; with none left, the mobile app gets an error."""
    entry = await add_relay(hass, [phone])
    dr.async_get(hass).async_remove_device(phone)

    client = await hass_client_no_auth()
    response = await client.post(
        RELAY_PUSH.format(entry.entry_id), json={"message": "Hi", "push_token": "relay-token"}
    )

    assert response.status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert (await response.json())["message"] == "Relay Phone has no output phone"
