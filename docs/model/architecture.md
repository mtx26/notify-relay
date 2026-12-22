# Architecture and structure

## Components

Which parts of Home Assistant the relay uses, and from which module. It reaches the mobile app
only through its public paths (registration flow, notify actions, push URL).

```mermaid
---
title: Modules of notify_relay and what they use
---
flowchart LR
    %% sync: calls custom_components.notify_relay
    subgraph pkg["custom#95;components/notify#95;relay"]
        subgraph init["#95;#95;init#95;#95;.py"]
            setup["async_setup()<br/>async_setup_entry()<br/>async_remove_entry()"]
            view["RelayView.post()"]
            relay["async_relay()"]
        end
        flows["config#95;flow.py<br/>NotifyRelayConfigFlow<br/>NotifyRelayOptionsFlow"]
    end

    subgraph ha["Home Assistant Core"]
        http["http"]
        mobile["mobile_app"]
        auth["auth"]
        devices["device_registry"]
        template["template"]
    end

    setup -- "push URL view" --> http
    setup -- "registers the phone" --> mobile
    setup -- "system user" --> auth
    view --> relay
    relay -- "quiet condition" --> template
    relay -- "output phones" --> devices
    relay -- "notify.mobile_app_*" --> mobile
    flows -- "choice of phones" --> devices
```

Everything runs inside Home Assistant: the relay's push URL is on the internal URL
(`get_url(allow_external=False, allow_cloud=False)`), so only the real phones' own pushes leave
the host.

## Classes

Three classes, each extending a Home Assistant one: `NotifyRelayConfigFlow` (`ConfigFlow`),
`NotifyRelayOptionsFlow` (`OptionsFlow`) and `RelayView` (`HomeAssistantView`). The rules are
plain functions of `__init__.py` (`async_relay`, `_is_quiet`, `_quieted`, `_output_services`,
`_async_forward`).
One `RelayView` serves every relay: it finds the relay's entry from the URL at each request.
