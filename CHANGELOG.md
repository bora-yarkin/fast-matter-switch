# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/). Versions follow [semantic versioning](https://semver.org/).

## [Unreleased]

## [0.7.0]

- **Blueprint for Matter dimmers, dials and scroll wheels**, installed by the integration. Setting the integration up copies `matter_dimmer.yaml` into `/config/blueprints/automation/fast_matter_switch/` (a copy that differs is replaced, so updates reach it; removing the integration leaves it). Up to three groups of lights, each with its own turn up, turn down and press buttons (any button numbers, so a BILRESA scroll wheel's three groups or a dimmer with up and down buttons), what a turn changes (brightness, colour temperature or colour), what a press does (toggle or a reset) and actions for a double and a long press. Every notch of a turn acts as the wheel reports it, and a turn sends absolute values that the blueprint tracks (progress kept in a text helper), so a light that reports its state late cannot make a step go the wrong way. See the README.

## [0.6.0]

- **Reachable sensors.** A battery-powered Matter device (a BILRESA remote, a door sensor) sleeps between presses, so Home Assistant keeps showing it as available after it has left the network. Every such device (a sleepy end device in the Thread mesh) is now pinged through the Matter server every ten minutes and gets a `binary_sensor.<area>_<device>_reachable`: on when it answered, off when it did not, unavailable (not off) while the Matter server cannot be asked; `last_reachable` says when it last answered. The sensor is linked to the Matter device, so it appears on the device's page. This is the code of the separate Matter reachability integration, which is gone: after updating, delete that integration, and Home Control's device-offline notification watches the sensors.

## [0.5.0]

- The `fast_matter_switch_event` bus event carries `fast_event_type` (`press`, `double_press` or `long_press`) when the button's event entity reports something for it, so other integrations can use the same rule without repeating it.

## [0.4.2]

- Installation notes now describe the Marketplace that replaces HACS in Home Assistant 2026.11. No change in behaviour.

## [0.4.1]

- The manifest keys are in the order Home Assistant's validation (hassfest) requires. No change in behaviour.

## [0.4.0]

- Latching switches (rockers that stay in a position) are reported on the event bus as `switch_latched`, with the `position` they moved to.
- Documentation for every Matter switch: installation with HACS as a custom repository or by hand, automations in the editor and in YAML, the bus event's fields, troubleshooting.
- The repository is public: manifest links point at it.

## [0.3.0]

- Every Matter button gets an event entity (`event.<button>_fast`) that reports `press`, `double_press` and `long_press`, so an automation can use the editor's **Event received** trigger with no YAML. The second touch of a double press, or a press a switch reports twice (within 800 ms of the last touch), is not reported as a `press`. The entity follows the Matter button: added with it, removed with it. The bus event is unchanged.
- Initial version.
- A message that cannot be read no longer stops the relay: it is logged and skipped, and values of the wrong type are ignored.
- A connection that drops at once is retried more and more slowly instead of every second.
- Tests, `AGENTS.md`, and a test job in the workflow.
