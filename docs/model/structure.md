# Structural model

Logical view: the integration's classes and the Home Assistant classes they extend. The
functions of `__init__.py` and `config_flow.py` appear as `«module»` classes, since the relay's
rules are plain functions.

```mermaid
---
title: Classes of Notify Relay
---
classDiagram
    direction LR
    class ConfigFlow { <<Home Assistant>> }
    class OptionsFlow { <<Home Assistant>> }
    class HomeAssistantView { <<Home Assistant>> }
    class ConfigEntry {
        <<Home Assistant>>
        entry_id: str
        title: str
        data: dict
        options: dict
        state: ConfigEntryState
    }
    class NotifyRelayConfigFlow {
        VERSION: int = 1
        async_step_user(user_input) ConfigFlowResult
        async_get_options_flow(config_entry)$ OptionsFlow
    }
    class NotifyRelayOptionsFlow {
        async_step_init(user_input) ConfigFlowResult
    }
    class config_flow {
        <<module>>
        TARGETS: DeviceSelector
        _rules_schema(defaults) dict
        _rules_errors(hass, user_input, own_webhook) dict
    }
    class RelayView {
        url: str = PUSH_PATH
        name: str
        requires_auth: bool = False
        post(request, entry_id) Response
    }
    class notify_relay {
        <<module>>
        async_setup(hass, config) bool
        async_setup_entry(hass, entry) bool
        async_unload_entry(hass, entry) bool
        async_remove_entry(hass, entry) None
        async_relay(hass, entry, body) None
        _is_quiet(hass, entry) bool
        _quieted(data) dict
        _output_services(hass, entry) list
        _phone_entry(hass, entry) ConfigEntry
        _async_register_phone(hass, entry, push_url) None
    }

    ConfigFlow <|-- NotifyRelayConfigFlow
    OptionsFlow <|-- NotifyRelayOptionsFlow
    HomeAssistantView <|-- RelayView
    NotifyRelayConfigFlow ..> NotifyRelayOptionsFlow : creates
    NotifyRelayConfigFlow ..> config_flow : uses
    NotifyRelayOptionsFlow ..> config_flow : uses
    NotifyRelayConfigFlow ..> ConfigEntry : creates
    NotifyRelayOptionsFlow "*" --> "1" ConfigEntry : config_entry
    notify_relay ..> RelayView : registers
    RelayView ..> notify_relay : async_relay
    RelayView ..> ConfigEntry : looks up by entry_id
```

One `RelayView` serves every relay: it finds the relay's `ConfigEntry` from the URL's
`entry_id` at each request, so it holds no reference to any relay.
