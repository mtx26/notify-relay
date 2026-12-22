"""Notify Relay: a phone of the mobile app that applies rules, then forwards to real phones.

Each relay registers itself as a mobile_app phone whose push URL is this integration's own view:
every integration that offers a choice of phones offers the relay too, with no special support.
"""

from __future__ import annotations

import hmac
import logging
from http import HTTPStatus
from typing import Any

from aiohttp import web
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import (
    ConfigEntryNotReady,
    HomeAssistantError,
    TemplateError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.http import KEY_HASS, HomeAssistantView
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.template import Template, result_as_boolean
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import slugify

from .const import (
    APP_ID,
    APP_NAME,
    CONF_PUSH_TOKEN,
    CONF_QUIET,
    CONF_TARGETS,
    CONF_USER_ID,
    CONF_WEBHOOK_ID,
    DOMAIN,
    PUSH_PATH,
)

_LOGGER = logging.getLogger(__name__)
MOBILE_APP = "mobile_app"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the push URL of every relay."""
    hass.http.register_view(RelayView())
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Register the relay's phone the first time, and keep its push URL current."""
    try:
        push_url = get_url(hass, allow_external=False, allow_cloud=False) + PUSH_PATH.format(
            entry_id=entry.entry_id
        )
    except NoURLAvailableError as err:
        raise ConfigEntryNotReady("Home Assistant has no internal URL yet") from err

    phone = _phone_entry(hass, entry)
    if phone is None:
        await _async_register_phone(hass, entry, push_url)
    elif phone.data["app_data"].get("push_url") != push_url:
        # The internal URL changed: the mobile app reads the registration at each send.
        app_data = {**phone.data["app_data"], "push_url": push_url}
        hass.config_entries.async_update_entry(phone, data={**phone.data, "app_data": app_data})
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Nothing to unload: the view refuses relays that are not loaded."""
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the relay's phone and its user."""
    if phone := _phone_entry(hass, entry):
        await hass.config_entries.async_remove(phone.entry_id)
    if (user_id := entry.data.get(CONF_USER_ID)) and (
        user := await hass.auth.async_get_user(user_id)
    ):
        await hass.auth.async_remove_user(user)


def _phone_entry(hass: HomeAssistant, entry: ConfigEntry) -> ConfigEntry | None:
    """Return the mobile_app entry of the relay's phone."""
    for phone in hass.config_entries.async_entries(MOBILE_APP):
        if phone.data.get(CONF_WEBHOOK_ID) == entry.data[CONF_WEBHOOK_ID]:
            return phone
    return None


async def _async_register_phone(hass: HomeAssistant, entry: ConfigEntry, push_url: str) -> None:
    """Register the relay as a phone, as the mobile app's registration API does."""
    # A phone removed from the mobile app comes back with the relay's user: never a second one.
    user_id = entry.data.get(CONF_USER_ID)
    user = await hass.auth.async_get_user(user_id) if user_id else None
    if user is None:
        # A system user, local only and in no person: the phone tracks no one, never uses the cloud.
        user = await hass.auth.async_create_system_user(
            f"{APP_NAME}: {entry.title}", local_only=True
        )
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_USER_ID: user.id})
    version = (await async_get_integration(hass, DOMAIN)).version
    # Without a device id, the mobile app's registration step always creates the phone.
    await hass.config_entries.flow.async_init(
        MOBILE_APP,
        context={"source": "registration"},
        data={
            "app_data": {"push_token": entry.data[CONF_PUSH_TOKEN], "push_url": push_url},
            "app_id": APP_ID,
            "app_name": APP_NAME,
            "app_version": str(version),
            "device_name": entry.title,
            "manufacturer": APP_NAME,
            "model": "Relay",
            "os_name": APP_NAME,
            "os_version": str(version),
            "supports_encryption": False,
            "user_id": user.id,
            CONF_WEBHOOK_ID: entry.data[CONF_WEBHOOK_ID],
        },
    )


class RelayView(HomeAssistantView):
    """Push URL of the relays: the mobile app posts each notification here."""

    url = PUSH_PATH
    name = "api:notify_relay:push"
    # The mobile app sends no credentials: the relay's push token, in the body, is the proof.
    requires_auth = False

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        """Relay one notification, answering as a push service does."""
        hass = request.app[KEY_HASS]
        try:
            body = await request.json()
        except ValueError:
            return self.json_message("Invalid JSON", HTTPStatus.BAD_REQUEST)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            return self._refuse(entry_id, "unknown relay")
        if entry.state is not ConfigEntryState.LOADED:
            return self._refuse(entry_id, "relay not loaded")
        if not isinstance(body, dict) or not hmac.compare_digest(
            str(body.get("push_token", "")).encode(), entry.data[CONF_PUSH_TOKEN].encode()
        ):
            return self._refuse(entry_id, "wrong push token")
        try:
            async_relay(hass, entry, body)
        except HomeAssistantError as err:
            return self.json_message(str(err), HTTPStatus.INTERNAL_SERVER_ERROR)
        return self.json({}, HTTPStatus.CREATED)

    def _refuse(self, entry_id: str, reason: str) -> web.Response:
        """Answer 401, logged here: the mobile app logs only a generic delivery error."""
        _LOGGER.warning("Notification refused (401) for relay %r: %s", entry_id, reason)
        return self.json_message("Unknown relay or push token", HTTPStatus.UNAUTHORIZED)


@callback
def async_relay(hass: HomeAssistant, entry: ConfigEntry, body: dict[str, Any]) -> None:
    """Apply the relay's rules to a notification, then start sending it to each output phone."""
    call: dict[str, Any] = {"message": body.get("message", "")}
    if "title" in body:
        call["title"] = body["title"]
    if "data" in body:
        call["data"] = body["data"]
    if _is_quiet(hass, entry):
        call["data"] = _quieted(call.get("data"))

    services = _output_services(hass, entry)
    if not services:
        raise HomeAssistantError(f"{entry.title} has no output phone")
    # Each phone on its own, after the answer: the mobile app cancels the relay's request after
    # 10 s, and a slow or offline phone must not hold back the others.
    for service in services:
        hass.async_create_background_task(
            _async_forward(hass, entry, service, call), f"{DOMAIN}: {entry.title} to {service}"
        )


async def _async_forward(
    hass: HomeAssistant, entry: ConfigEntry, service: str, call: dict[str, Any]
) -> None:
    """Send a notification to one output phone; its failure is logged, as no one else is told."""
    try:
        await hass.services.async_call("notify", service, call, blocking=True)
    except HomeAssistantError as err:
        _LOGGER.warning("%s: could not forward to %s: %s", entry.title, service, err)


def _is_quiet(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Whether the quiet condition holds now (never, when there is none)."""
    if not (quiet := entry.options.get(CONF_QUIET)):
        return False
    try:
        return result_as_boolean(Template(quiet, hass).async_render(parse_result=False))
    except TemplateError as err:
        # Better a notification that rings than one lost to a broken condition.
        _LOGGER.error("%s: quiet condition failed, notification not quieted: %s", entry.title, err)
        return False


def _quieted(data: dict[str, Any] | None) -> dict[str, Any]:
    """Make a notification silent: passive on iOS, without a sound (critical alerts included)."""
    data = dict(data or {})
    push = dict(data.get("push") or {})
    push["interruption-level"] = "passive"
    push.pop("sound", None)
    data["push"] = push
    return data


def _output_services(hass: HomeAssistant, entry: ConfigEntry) -> list[str]:
    """Notify services of the output phones that are still registered."""
    devices = dr.async_get(hass)
    services = []
    for device_id in entry.options.get(CONF_TARGETS, []):
        device = devices.async_get(device_id)
        phone = device and hass.config_entries.async_get_entry(device.config_entry_id)
        # The mobile app names each phone's action after its registered name.
        service = (
            phone
            and phone.domain == MOBILE_APP
            and f"mobile_app_{slugify(phone.data['device_name'])}"
        )
        if service and hass.services.has_service("notify", service):
            services.append(service)
        else:
            _LOGGER.warning("%s: output phone %s is no longer registered", entry.title, device_id)
    return services
