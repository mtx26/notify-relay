"""Config flow of Notify Relay: one entry per relay."""

from __future__ import annotations

import secrets
from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import CONF_PUSH_TOKEN, CONF_QUIET, CONF_TARGETS, CONF_WEBHOOK_ID, DOMAIN

TARGETS = selector.DeviceSelector(
    selector.DeviceSelectorConfig(
        multiple=True, filter=selector.DeviceFilterSelectorConfig(integration="mobile_app")
    )
)


def _rules_schema(defaults: dict[str, Any]) -> dict[Any, Any]:
    """Fields shared by the creation and the options: output phones and quiet condition."""
    return {
        probatio.Required(CONF_TARGETS, default=defaults.get(CONF_TARGETS, [])): TARGETS,
        probatio.Optional(
            CONF_QUIET, description={"suggested_value": defaults.get(CONF_QUIET)}
        ): selector.TemplateSelector(),
    }


def _rules_errors(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    """Errors of the output phones (the template selector validates the quiet condition)."""
    errors: dict[str, str] = {}
    # A relay's phone, its own included, could send a notification round in a loop.
    relays = {relay.data[CONF_WEBHOOK_ID] for relay in hass.config_entries.async_entries(DOMAIN)}
    if not user_input.get(CONF_TARGETS):
        errors[CONF_TARGETS] = "no_target"
    elif any(
        entry.data.get(CONF_WEBHOOK_ID) in relays
        for device_id in user_input[CONF_TARGETS]
        if (device := dr.async_get(hass).async_get(device_id))
        and (entry := hass.config_entries.async_get_entry(device.config_entry_id))
    ):
        errors[CONF_TARGETS] = "relay_target"
    return errors


class NotifyRelayConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a relay: its phone name, output phones and quiet condition."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the relay's settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            errors = _rules_errors(self.hass, user_input)
            # Two phones with the same name would share one notify action.
            if not any(c.isalnum() for c in name) or any(
                slugify(phone.data["device_name"]) == slugify(name)
                for phone in self.hass.config_entries.async_entries("mobile_app")
            ):
                errors[CONF_NAME] = "name_exists"
            if not errors:
                options = {CONF_TARGETS: user_input[CONF_TARGETS]}
                if quiet := user_input.get(CONF_QUIET):
                    options[CONF_QUIET] = quiet
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_PUSH_TOKEN: secrets.token_hex(),
                        CONF_WEBHOOK_ID: secrets.token_hex(),
                    },
                    options=options,
                )
        defaults = user_input or {}
        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_NAME, default=defaults.get(CONF_NAME, "")): str,
                    **_rules_schema(defaults),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Edit the output phones and quiet condition."""
        return NotifyRelayOptionsFlow()


class NotifyRelayOptionsFlow(OptionsFlow):
    """Edit a relay's output phones and quiet condition (read at each notification)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new settings."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _rules_errors(self.hass, user_input)
            if not errors:
                options = {CONF_TARGETS: user_input[CONF_TARGETS]}
                if quiet := user_input.get(CONF_QUIET):
                    options[CONF_QUIET] = quiet
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                _rules_schema(user_input or dict(self.config_entry.options))
            ),
            errors=errors,
        )
