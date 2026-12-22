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
    Note over M: A 4xx or 5xx answer is only logged: the sender is never told.
```

Forwards run one after another, within the 10 s the mobile app waits for the answer. A quiet
condition that fails to render counts as false; a `HomeAssistantError` while forwarding also
answers 500. A relay answers only once loaded: without an internal URL, its setup raises
`ConfigEntryNotReady` and Home Assistant retries it. [Configuration](../configuration.md#rules)
says what *silent* means on iOS and Android.
