# Notify Relay

[![Marketplace | HACS: custom repository](https://img.shields.io/badge/Marketplace%20%7C%20HACS-custom%20repository-41BDF5.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mtx26&repository=notify-relay&category=integration)
[![Release](https://img.shields.io/github/v/release/mtx26/notify-relay)](https://github.com/mtx26/notify-relay/releases/latest)
[![CI](https://github.com/mtx26/notify-relay/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mtx26/notify-relay/actions/workflows/ci.yml?query=branch%3Amain)
[![Home Assistant 2026.10+](https://img.shields.io/badge/Home%20Assistant-2026.10%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Home Assistant integration that adds a virtual **mobile app phone**: every notification sent
to it goes through your rules, then on to the real phones you chose.

Because the relay is a mobile app phone, every integration and blueprint that lets you pick a
phone offers it too, with no special support. They keep sending standard mobile app
notifications; your own rules (for example, silence at night) live in one place: the relay.

## Features

- **Works everywhere a phone is offered**: the relay's action is `notify.mobile_app_<name>`,
  like a real phone.
- **Several relays**, each with its own phone name, output phones and rules.
- **Quiet condition**: a template; while it is true, notifications arrive without sound.
- **Nothing lost**: titles, messages, actions, groups, tags and commands are forwarded as they
  came; notification actions keep working.
- **Local only**: no cloud, no tracked person.

## Requirements

- Home Assistant 2026.10 or newer.
- The Mobile App integration, with at least one phone running the companion app.

## Install

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mtx26&repository=notify-relay&category=integration)
[![Open your Home Assistant instance and start setting up Notify Relay.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=notify_relay)

1. Add this repository as a custom integration repository (first button), then install
   Notify Relay. Its versions are this repository's `vX.Y.Z` releases.
2. Restart Home Assistant, then add a relay (second button): choose its phone name, its output
   phones and, optionally, its quiet condition.
3. Pick the relay's phone wherever you would pick a real phone.

## Documentation

- [Configuration and behaviour](docs/configuration.md)
- [Software model](docs/model/)

## Support

Report bugs and ask questions in [GitHub issues](https://github.com/mtx26/notify-relay/issues).

## License

[MIT](LICENSE)
