# What a relay stores

Notify Relay has no storage of its own: what a relay keeps lives in Home Assistant's registries,
under `.storage/`, and each notification reads it again. Removing a relay removes its phone and
its user (composition).

```mermaid
---
title: Persistent data of a relay
---
classDiagram
    %% sync: data
    direction LR
    class RelayEntry {
        <<ConfigEntry notify_relay>>
        entry_id: str #123;PK#125;
        title: str
        data.push_token: str
        data.webhook_id: str #123;unique#125;
        data.user_id: str #123;FK#125;
        options.targets: list~str~ #123;FK#125;
        options.quiet: str [0..1]
    }
    class PhoneRegistration {
        <<ConfigEntry mobile_app>>
        entry_id: str #123;PK#125;
        data.webhook_id: str #123;unique#125;
        data.device_id: str #123;unique#125;
        data.device_name: str
        data.user_id: str #123;FK#125;
        data.app_data.push_url: str
        data.app_data.push_token: str
        data.app_id: str
        data.app_name: str
        data.app_version: str
        data.manufacturer: str
        data.model: str
        data.os_name: str
        data.os_version: str
        data.supports_encryption: bool
    }
    class MobileAppDevice {
        <<DeviceEntry>>
        id: str #123;PK#125;
        config_entry_id: str #123;FK#125;
    }
    class SystemUser {
        <<User>>
        id: str #123;PK#125;
        system_generated: bool = true
        local_only: bool = true
    }
    RelayEntry "0..1" *-- "1" PhoneRegistration : same webhook_id
    RelayEntry "1" *-- "1" SystemUser : user_id
    PhoneRegistration "1" --> "0..1" SystemUser : user_id
    PhoneRegistration "1" -- "1" MobileAppDevice : config_entry_id
    RelayEntry "*" --> "1..*" MobileAppDevice : targets
```

Both entries are in `.storage/core.config_entries`, the device in `.storage/core.device_registry`,
the user in `.storage/auth`. The config flow writes `push_token`, `webhook_id` (random) and the
options; the first setup adds `user_id` and registers the phone through the mobile app's
registration flow, which adds `device_id`. A setup that finds the phone removed registers it
again with the same user. `targets` are devices of real phones, never a relay's phone, its own
included (`relay_target`).
