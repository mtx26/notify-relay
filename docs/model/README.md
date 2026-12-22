# Software model

Notify Relay is a Home Assistant integration that adds a virtual mobile app phone, the relay:
notifications sent to it get the home's rules (a quiet condition), then go on to real phones.
This model is for contributors who need to see how the relay plugs into the mobile app.

| Model | 4+1 view | Diagrams |
|---|---|---|
| Architectural | Development, physical | [Components](architecture.md#components), [Deployment](architecture.md#deployment) |
| Structural | Logical | [Classes](structure.md) |
| Dynamic | Process, scenarios (+1) | [Use cases](behaviour.md#use-cases), [Notification sequence](behaviour.md#how-a-notification-goes-through), [Silence or forward](behaviour.md#silence-or-forward), [Life of a relay](behaviour.md#life-of-a-relay) |
| Data | Persistent data | [Persistent data of a relay](data.md) |

Views follow Kruchten's 4+1 model:

- Architectural model: development view (modules and their dependencies) and physical view
  (where it runs).
- Structural model: logical view (the main classes of the code).
- Dynamic model: process view (sequences, states, activities) and scenarios (use cases and
  their specifications).
- Data model: the data that outlives a restart.

Names in the diagrams are those of the code.
