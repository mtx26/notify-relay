# Behaviour

## How a notification goes through

What happens between a sender and the output phones, with every answer the relay can give.

```mermaid
sequenceDiagram
    title How a notification goes through the relay
    %% sync: calls custom_components.notify_relay
    participant S as Sender
    participant M as Mobile App integration
    participant R as RelayView
    participant P as Output phones

    S->>M: notify.mobile_app_<relay>(message, title, data)
    M->>R: post(request, entry_id)<br/>body: notification, push_token, registration_info
    alt body is not JSON
        R-->>M: 400 Bad Request
    else unknown or unloaded relay, or wrong push_token
        R->>R: _refuse(entry_id, reason)<br/>logs the reason, never the token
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
        R-->>M: 201 Created
        par a background task per output phone
            R->>R: _async_forward(hass, entry, service, call)
            R->>M: notify.mobile_app_<phone>(message, title, data)
            M-)P: push notification
        end
    end
    Note over M: A 4xx or 5xx answer is only logged: the sender is never told.
```

The relay answers before forwarding: the mobile app gives up on it after 10 s and Home Assistant
then cancels the request. Each output phone gets its own background task, so a slow or offline
phone delays or loses only its own notification; the relay logs that failure with the phone's
notify action. A quiet condition that fails to render counts as false. A relay answers only once
loaded: without an internal URL, its setup raises `ConfigEntryNotReady` and Home Assistant
retries it. [Configuration](../configuration.md#rules) says what *silent* means on iOS and
Android.
