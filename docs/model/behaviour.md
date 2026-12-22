# Dynamic model

Process view and scenarios: what people and integrations do with a relay, how a notification
goes through it, how it decides to silence a notification, and the life of a relay.

## Use cases

The relay's goals, seen from its users. The administrator sets relays up; any sender
(integration, automation, blueprint) only knows a mobile app phone.

```mermaid
---
title: Notify Relay use cases
---
flowchart LR
    admin["👤 Administrator"]
    sender["👤 Sender<br/>(integration, automation)"]

    subgraph system["Notify Relay"]
        create(["Create a relay"])
        register(["Register the relay's phone"])
        change(["Change a relay's rules"])
        remove(["Remove a relay"])
        relay(["Relay a notification"])
        silence(["Silence the notification"])
    end

    mobile["⚙️ Mobile App integration"]
    phones["📱 Output phones"]

    admin --- create
    admin --- change
    admin --- remove
    sender --- relay
    create -. "«include»" .-> register
    silence -. "«extend» [quiet condition true]" .-> relay
    register --- mobile
    remove --- mobile
    relay --- mobile
    relay --- phones
```

| ID | UC1 |
|---|---|
| Name | Relay a notification |
| Description | A notification sent to the relay's phone reaches each output phone, silenced while the quiet condition holds. |
| Primary actor | Sender |
| Preconditions | The relay's phone is registered with the mobile app. |
| Postconditions | Each registered output phone received the notification; the mobile app got `201 Created`. |
| Main scenario | 1. The sender calls `notify.mobile_app_<relay>`.<br>2. The mobile app posts the notification and the push token to the relay's push URL.<br>3. The relay checks the push token.<br>4. The quiet condition is false: the notification is kept as it came.<br>5. The relay calls `notify.mobile_app_<phone>` for each registered output phone.<br>6. The relay answers `201 Created`. |
| Alternate scenarios | 2a. The body is not JSON: the relay answers `400 Bad Request`; the mobile app logs the error. End.<br>3a. Unknown or unloaded relay, or wrong push token: `401 Unauthorized`; the mobile app logs the error. End.<br>4a. The quiet condition is true: the notification is made silent. Back to 5.<br>4b. The quiet condition fails to render: the error is logged, the notification is kept. Back to 5.<br>5a. An output phone is no longer registered: it is skipped and logged.<br>5b. No output phone is left: `500 Internal Server Error`; the mobile app logs the error. End. |
| Trigger | A notification sent to the relay's phone. |

| ID | UC2 |
|---|---|
| Name | Create a relay |
| Description | The administrator adds a relay: a new mobile app phone with its output phones and quiet condition. |
| Primary actor | Administrator |
| Preconditions | The mobile app integration is set up. |
| Postconditions | The relay's entry, phone and system user exist; `notify.mobile_app_<name>` is available. |
| Main scenario | 1. The administrator adds Notify Relay.<br>2. They enter the phone name, the output phones and, optionally, the quiet condition.<br>3. The flow checks the name and the output phones, then creates the entry with a random push token and webhook id.<br>4. The relay builds its push URL from Home Assistant's internal URL.<br>5. The relay creates its local-only system user and registers its phone with the mobile app (includes *Register the relay's phone*). |
| Alternate scenarios | 3a. The name has no letter or digit, or a phone already has it: `name_exists`. Back to 2.<br>3b. No output phone: `no_target`. Back to 2.<br>4a. Home Assistant has no internal URL: the setup is retried later. Back to 4. |
| Trigger | The administrator adds the integration. |

Options flow (*Change a relay's rules*) refuses the relay's own phone as an output phone
(`self_target`); see [Configuration](../configuration.md#settings).

## How a notification goes through

The main scenario of UC1 with its alternatives. The mobile app waits for the relay's answer;
any answer other than 2xx is only logged by the mobile app, so the sender is never told.

```mermaid
sequenceDiagram
    title How a notification goes through the relay
    participant S as Sender
    participant M as Mobile App integration
    participant R as RelayView
    participant P as Output phones

    S->>M: notify.mobile_app_<relay>(message, title, data)
    M->>R: post(request, entry_id)<br/>body: notification, push_token, registration_info
    alt body is not JSON
        R-->>M: 400 Bad Request
    else unknown or unloaded relay, or wrong push_token
        R-->>M: 401 Unauthorized
    else push_token matches
        R->>R: async_relay(hass, entry, body)
        R->>R: _is_quiet(hass, entry)
        opt quiet condition true
            R->>R: _quieted(data)
        end
        R->>R: _output_services(hass, entry)
        break no output phone left
            R-->>M: 500 Internal Server Error
        end
        loop each output phone
            R->>M: notify.mobile_app_<phone>(message, title, data)
            M-)P: push notification
        end
        R-->>M: 201 Created
    end
    Note over M: A 4xx or 5xx answer is logged, not raised to the sender.
```

A `HomeAssistantError` raised while forwarding (for example by an output phone's notify
action) also ends in `500 Internal Server Error`.

## Silence or forward

The decision `async_relay` takes for each notification. A broken condition never loses a
notification: it is forwarded as it came.

```mermaid
---
title: Silence or forward (async_relay)
---
flowchart TD
    start(( )) --> copy["Copy message, title and data"]
    copy --> hasQuiet{"quiet option?"}
    hasQuiet -- "[none]" --> keep{" "}
    hasQuiet -- "[set]" --> render["Render the quiet template"]
    render --> rendered{"rendered?"}
    rendered -- "[TemplateError]" --> logError["Log the error"]
    logError --> keep
    rendered -- "[yes]" --> isTrue{"result true?"}
    isTrue -- "[false]" --> keep
    isTrue -- "[true]" --> quieted["_quieted: interruption-level passive,<br/>sound removed"]
    quieted --> pick
    keep --> pick["_output_services: keep the registered<br/>mobile app phones, log the others"]
    pick --> any{"output phone left?"}
    any -- "[no]" --> raise["Raise HomeAssistantError"]
    raise --> failed((( )))
    any -- "[yes]" --> forward["Call notify.mobile_app_&lt;phone&gt;<br/>for each output phone"]
    forward --> done((( )))

    classDef initial fill:#000,stroke:#000
    class start initial
```

`keep` merges the three paths where the notification stays unchanged. `_is_quiet` returns
false for each of them; [Configuration](../configuration.md#rules) says what *silent* means on
iOS and Android.

## Life of a relay

One relay's config entry, in Home Assistant's `ConfigEntryState` names. The push URL view
answers only a `LOADED` relay.

```mermaid
---
title: Relay config entry
---
stateDiagram-v2
    [*] --> NOT_LOADED : created
    NOT_LOADED --> LOADED : setup [internal URL] / register or update the phone
    NOT_LOADED --> SETUP_RETRY : setup [no internal URL]
    SETUP_RETRY --> LOADED : retry [internal URL] / register or update the phone
    SETUP_RETRY --> SETUP_RETRY : retry [no internal URL]
    LOADED --> NOT_LOADED : unload
    SETUP_RETRY --> NOT_LOADED : unload
    NOT_LOADED --> [*] : remove / remove the phone and the user
```

`NotifyRelayConfigFlow` creates the entry; *setup* and *retry* run `async_setup_entry`, which
raises `ConfigEntryNotReady` without an internal URL; *remove* runs `async_remove_entry`. Home
Assistant unloads an entry before removing it. A relay registers its phone only once: a new
setup finds the phone by its `webhook_id` and only follows a changed internal URL.
