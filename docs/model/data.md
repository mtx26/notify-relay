# Data model

Notify Relay has no storage of its own: everything it keeps lives in Home Assistant's
registries, under `.storage/`. It keeps no state between notifications either; each one reads
the relay's entry again.

```mermaid
---
title: Persistent data of a relay
---
classDiagram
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
        data.app_id: str
        data.app_data.push_url: str
        data.app_data.push_token: str
        data.user_id: str #123;FK#125;
    }
    class MobileAppDevice {
        <<DeviceEntry>>
        id: str #123;PK#125;
        config_entry_id: str #123;FK#125;
        identifiers: set~tuple~ #123;unique#125;
    }
    class SystemUser {
        <<User>>
        id: str #123;PK#125;
        name: str
        system_generated: bool = true
        local_only: bool = true
    }
    RelayEntry "0..1" *-- "1" PhoneRegistration : its phone, same webhook_id
    RelayEntry "1" *-- "1" SystemUser : user_id
    PhoneRegistration "1" --> "0..1" SystemUser : user_id
    PhoneRegistration "1" -- "1" MobileAppDevice : config_entry_id
    RelayEntry "*" --> "1..*" MobileAppDevice : targets (output phones)
```

`PhoneRegistration` and `MobileAppDevice` are the mobile app's own records: one pair for the
relay's phone, one for each real phone; only the relay's phone has a `SystemUser`. A relay's
`targets` point to the devices of real phones, never to its own (`self_target`). Composition:
removing a relay removes its phone and its user (`async_remove_entry`).

| Data | Stored in | Written by | Read by |
|---|---|---|---|
| `RelayEntry.data`: `push_token`, `webhook_id` | `.storage/core.config_entries` | `NotifyRelayConfigFlow`, once, random (`secrets.token_hex`) | `RelayView` (token check), `_phone_entry` |
| `RelayEntry.data.user_id` | `.storage/core.config_entries` | `_async_register_phone`, at the first setup | `async_remove_entry` |
| `RelayEntry.options`: `targets`, `quiet` | `.storage/core.config_entries` | `NotifyRelayConfigFlow`, `NotifyRelayOptionsFlow` | `async_relay`, at each notification (no reload needed) |
| `PhoneRegistration` | `.storage/core.config_entries` | Mobile app registration flow, started by `_async_register_phone`; `async_setup_entry` updates `push_url` when the internal URL changes | Mobile app (push URL and token at each send); `_output_services` (`device_name` of output phones) |
| `MobileAppDevice` | `.storage/core.device_registry` | Mobile app, when it sets the phone up | Config and options flows (choice of output phones), `_output_services` |
| `SystemUser` | `.storage/auth` | `_async_register_phone` | Mobile app (owner of the phone); removed by `async_remove_entry` |

The mobile app also stores a `device_tracker` entity for each registration, the relay's
included. The relay's user belongs to no person, so this tracker follows no one.
