# Architectural model

## Components

Development view: the integration's modules and the parts of Home Assistant they use. The
relay talks to the mobile app only through its public paths (registration flow, notify
actions, push URL), so it needs no change in the mobile app.

```mermaid
---
title: Modules of custom_components/notify_relay
---
flowchart LR
    subgraph pkg["custom#95;components/notify#95;relay"]
        subgraph init["#95;#95;init#95;#95;.py"]
            setup["async_setup<br/>async_setup_entry<br/>async_remove_entry"]
            view["RelayView"]
            relay["async_relay<br/>(rules)"]
        end
        subgraph cf["config#95;flow.py"]
            flows["NotifyRelayConfigFlow<br/>NotifyRelayOptionsFlow"]
        end
        const["const.py"]
    end

    subgraph ha["Home Assistant Core"]
        http["http"]
        mobile["mobile_app"]
        auth["auth"]
        devices["device_registry"]
        template["template"]
    end

    setup -- "register_view" --> http
    setup -- "registration flow" --> mobile
    setup -- "system user" --> auth
    view --> relay
    relay -- "quiet condition" --> template
    relay -- "output phones" --> devices
    relay -- "notify.mobile_app_*" --> mobile
    flows -- "choice of phones" --> devices
    init --> const
    cf --> const
```

`strings.json` and `translations/` hold the flows' texts; `manifest.json` declares the `http`
and `mobile_app` dependencies.

## Deployment

Physical view: everything runs inside one Home Assistant instance; only the real phones'
notifications leave it, as they would without the relay.

```mermaid
---
title: Where a relayed notification travels
---
flowchart LR
    subgraph host["Home Assistant host"]
        subgraph core["Home Assistant Core"]
            mobile["mobile_app"]
            server["HTTP server<br/>(internal URL)"]
            relay["notify_relay"]
            storage[(".storage/")]
        end
    end
    push["Push service of the companion app<br/>(real phone's push URL)"]
    subgraph phone["Real phone"]
        app["Companion app"]
    end

    mobile -- "POST /api/notify_relay/push/&lt;entry id&gt;" --> server
    server --> relay
    relay -- "notify.mobile_app_&lt;phone&gt;" --> mobile
    mobile -- "HTTPS push" --> push
    push --> app
    mobile -. "local push channel (WebSocket)" .-> app
    relay --- storage
```

The relay's push URL is on Home Assistant's internal URL, never the external or cloud one
(`get_url(allow_external=False, allow_cloud=False)`): the extra hop stays on the host.
