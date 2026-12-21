"""Constants of Notify Relay."""

from typing import Final

DOMAIN: Final = "notify_relay"

# Entry data, set once when the relay is created.
CONF_PUSH_TOKEN: Final = "push_token"  # noqa: S105 (a key, not a secret)
CONF_USER_ID: Final = "user_id"
CONF_WEBHOOK_ID: Final = "webhook_id"

# Options, editable later.
CONF_TARGETS: Final = "targets"
CONF_QUIET: Final = "quiet"

APP_ID: Final = "io.github.mtx26.notify_relay"
APP_NAME: Final = "Notify Relay"
PUSH_PATH: Final = "/api/notify_relay/push/{entry_id}"
