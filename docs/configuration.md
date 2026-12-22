# Configuration and behaviour

## Settings

Each relay is one entry of the integration: add the integration again for another relay.

| Setting | When | Meaning |
|---|---|---|
| Phone name | Creation only | The name of the relay's phone. Its notify action is `notify.mobile_app_<name>`, as for a real phone. It must differ from every other phone's name. |
| Output phones | Creation, options | Mobile app phones that receive the relay's notifications. At least one; never a relay's phone, its own included, so that two relays cannot forward to each other in a loop. |
| Quiet condition | Creation, options | A template. While it renders true, notifications are made silent (see below). Empty (default): never. |

The options apply to the next notification, without a reload.

Example quiet condition, silent while an input boolean is on:

```jinja
{{ is_state('input_boolean.sleep', 'on') }}
```

## How a notification goes through

The [notification sequence](model/behaviour.md#how-a-notification-goes-through) shows each step,
including the answers to the mobile app and the quiet condition.

When a relay is created, it registers its phone with the mobile app integration, as the
companion app does. The phone's push URL is the relay's own address on Home Assistant's internal
URL (`/api/notify_relay/push/<entry id>`), and it carries a random push token. The relay keeps
the push URL current when the internal URL changes. The phone belongs to a local-only system
user that is in no person, so it tracks no one and never uses Home Assistant Cloud.

Removing a relay removes its phone and its user. If only its phone is removed from the mobile
app, the relay's next setup (reload or restart) registers it again, with the same user.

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
- The relay accepts a notification before forwarding it, then sends it to each output phone on its
  own: a slow or offline phone delays or loses only its own copy, and the relay logs that failure
  with the phone's notify action. The sender is never told.
- A removed output phone is skipped and logged. With no output phone left, the mobile app logs a
  delivery error for the relay.
- A notification for an unknown or unloaded relay, or with a wrong push token, is refused (401)
  and the relay logs why, never the token.
- Home Assistant needs an internal URL it can reach itself (Settings > System > Network); until
  it has one, the relay retries its setup.
