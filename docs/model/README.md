# Software model

Notify Relay adds a virtual mobile app phone to Home Assistant: notifications sent to it get the
home's rules (a quiet condition), then go on to real phones. This model is for contributors who
need to see how the relay plugs into the mobile app.

| Model | 4+1 view | Where |
|---|---|---|
| Architectural | Development, physical | [Components](architecture.md#components) |
| Structural | Logical | [Classes](architecture.md#classes) (text: three classes) |
| Dynamic | Process, scenarios | [How a notification goes through](behaviour.md) |
| Data | Persistent data | [What a relay stores](data.md) |

Names in the diagrams are those of the code. The CI test `tests/test_model_sync.py` keeps them
in sync: every `name(` in a `%% sync: calls` block exists in the integration, and the
`%% sync: data` block lists exactly the keys a real relay stores. CI also renders every diagram.
