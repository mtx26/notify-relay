"""The software model (docs/model/) matches the code, so it cannot silently go stale.

Only Mermaid blocks marked `%% sync: <kind>` are checked:
- `calls <module>`: every `name(` or `name` in backticks exists in that package;
- `data`: the classes and their `data.`/`options.` keys are exactly what a real relay stores.
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from pathlib import Path
from typing import Any

from homeassistant.config_entries import SOURCE_USER, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from custom_components.notify_relay.const import CONF_QUIET, CONF_TARGETS, CONF_USER_ID, DOMAIN

MODEL = Path(__file__).parents[1] / "docs" / "model"


def sync_blocks(kind: str) -> list[tuple[str, str, str]]:
    """(file, target, block) of each Mermaid block marked `%% sync: <kind> [target]`."""
    found = []
    for path in sorted(MODEL.glob("*.md")):
        for block in re.findall(r"```mermaid\n(.*?)```", path.read_text(), re.S):
            if match := re.search(rf"^\s*%% sync: {kind}\b ?(\S*)", block, re.M):
                found.append((path.name, match[1], block))
    return found


def package_names(package: str) -> set[str]:
    """Names defined in a package's modules, and the members of its classes."""
    root = importlib.import_module(package)
    modules = [root] + [
        importlib.import_module(f"{package}.{info.name}")
        for info in pkgutil.iter_modules(root.__path__)
    ]
    names: set[str] = set()
    for module in modules:
        names |= set(vars(module))
        for value in vars(module).values():
            if isinstance(value, type) and value.__module__.startswith(package):
                names |= set(dir(value))
    return names


def test_named_calls_exist() -> None:
    """A diagram names no function the code does not have."""
    blocks = sync_blocks("calls")
    assert blocks, "docs/model has no `%% sync: calls` block"
    for file, package, block in blocks:
        names = package_names(package)
        for call, quoted in re.findall(r"\b([A-Za-z_]\w*)\(|`([A-Za-z_]\w*)`", block):
            name = call or quoted
            assert name in names, f"{file}: `{name}` is not defined in {package}; fix the diagram"


def stored_keys(entry: ConfigEntry) -> set[str]:
    """`data.` and `options.` keys of an entry, one level of nested dicts included."""
    keys: set[str] = set()
    for section in ("data", "options"):
        for key, value in getattr(entry, section).items():
            if isinstance(value, dict):
                keys |= {f"{section}.{key}.{sub}" for sub in value}
            else:
                keys.add(f"{section}.{key}")
    return keys


async def test_data_model_is_what_a_relay_stores(hass: HomeAssistant, phone: str) -> None:
    """Create a relay through its real config flow, then compare data.md with what it stored."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Model", CONF_TARGETS: [phone], CONF_QUIET: "{{ false }}"}
    )
    await hass.async_block_till_done()
    relay: ConfigEntry = result["result"]
    registration = next(
        entry
        for entry in hass.config_entries.async_entries("mobile_app")
        if entry.data["webhook_id"] == relay.data["webhook_id"]
    )
    stored: dict[str, Any] = {
        "RelayEntry": relay,
        "PhoneRegistration": registration,
        "MobileAppDevice": dr.async_entries_for_config_entry(
            dr.async_get(hass), registration.entry_id
        )[0],
        "SystemUser": await hass.auth.async_get_user(relay.data[CONF_USER_ID]),
    }

    [(file, _, block)] = sync_blocks("data")
    classes = dict(re.findall(r"class (\w+) \{\n(.*?)\n\s*\}", block, re.S))
    assert set(classes) == set(stored), f"{file}: the stored records are {sorted(stored)}"
    for name, body in classes.items():
        record = stored[name]
        stereotype, *members = (line.strip() for line in body.splitlines())
        kind, *domain = stereotype.strip("<>").split()
        assert type(record).__name__ == kind, f"{file}: {name} is a {type(record).__name__}"
        assert domain in ([], [getattr(record, "domain", None)]), f"{file}: {name} domain"
        attributes = {member.split(":")[0]: member for member in members}
        if isinstance(record, ConfigEntry):
            drawn = {key for key in attributes if key.startswith(("data.", "options."))}
            real = stored_keys(record)
            assert drawn == real, (
                f"{file}: {name} misses {sorted(real - drawn)}, "
                f"is not stored: {sorted(drawn - real)}"
            )
        for attribute, member in attributes.items():
            if "." in attribute:
                continue
            assert hasattr(record, attribute), f"{file}: {name} has no `{attribute}`"
            if " = " in member:
                value = member.split(" = ")[1].split()[0]
                assert str(getattr(record, attribute)).lower() == value, f"{file}: {member}"
