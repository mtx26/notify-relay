# Configuration and behaviour

## Settings

Each relay is one entry of the integration: add the integration again for another relay.

| Setting | When | Meaning |
|---|---|---|
| Phone name | Creation only | The name of the relay's phone. Its notify action is `notify.mobile_app_<name>`, as for a real phone. It must differ from every other phone's name. |
| Output phones | Creation, options | Mobile app phones that receive the relay's notifications. At least one; never the relay itself. |
| Quiet condition | Creation, options | A template. While it renders true, notifications are made silent (see below). Empty (default): never. |

The options apply to the next notification, without a reload.

Example quiet condition, silent while an input boolean is on:

```jinja
{{ is_state('input_boolean.sleep', 'on') }}
```

## How a notification goes through

```mermaid
sequenceDiagram
    participant S as Sender (integration, automation)
    participant M as Mobile app integration
    participant R as Notify Relay
    participant P as Output phones
    S->>M: notify.mobile_app_<relay> (title, message, data)
    M->>R: POST push URL (notification, push token)
    R->>R: check the push token, apply the rules
    R->>M: notify.mobile_app_<phone> for each output phone
    M->>P: push notification
    R-->>M: 201 Created
```

When a relay is created, it registers its phone with the mobile app integration, as the
companion app does. The phone's push URL is the relay's own address on Home Assistant's internal
URL (`/api/notify_relay/push/<entry id>`), and it carries a random push token. The relay keeps
the push URL current when the internal URL changes. The phone belongs to a local-only system
user that is in no person, so it tracks no one and never uses Home Assistant Cloud.

Removing a relay removes its phone and its user.

## Rules

The relay forwards the notification as it came (`title`, `message`, `data`, including
`group`, `tag`, actions and commands such as `clear_notification`), changed only by its rules:

- **Quiet condition true**: `data.push.interruption-level` becomes `passive` and
  `data.push.sound` is removed, so iOS shows the notification without sound, critical alerts
  included. Android notifications follow their channel's sound settings; the relay does not
  change them.
- **Quiet condition fails to render**: the notification is forwarded unchanged and the error is
  logged: a notification that rings is better than one lost.

Actions keep working: the output phone fires `mobile_app_notification_action` as usual.

## Limits

- `notify.notify` and other calls that send to *all* phones of the mobile app also reach the
  relay, so its output phones receive such a notification twice. Send to chosen phones instead.
- A removed output phone is skipped and logged. With no output phone left, the mobile app logs a
  delivery error for the relay.
- Home Assistant needs an internal URL it can reach itself (Settings > System > Network); until
  it has one, the relay retries its setup.
