# Notify Relay

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mtx26&repository=notify-relay&category=integration)
[![Open your Home Assistant instance and start setting up Notify Relay.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=notify_relay)

A Home Assistant integration that adds a **phone of the mobile app** which is not a real phone:
every notification sent to it goes through the relay's rules, then on to the real phones you
chose.

Because the relay is a mobile app phone, every integration and blueprint that lets you pick a
phone offers it too, with no special support. They keep sending the standard notifications of
the mobile app; your own rules (for example, silence at night) live in one place: the relay.

- Several relays, each with its own phone name, output phones and rules.
- Quiet condition: a template; while it is true, notifications arrive without sound.

## Install

1. Add this repository as a custom integration repository (first button above), then install
   Notify Relay. Its versions are this repository's `vX.Y.Z` releases.
2. Restart Home Assistant, then add a relay (second button).

## Learn more

- [Configuration and behaviour](docs/configuration.md)
