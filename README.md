# Fast Matter switch

[![CI](https://github.com/bora-yarkin/fast-matter-switch/actions/workflows/ci.yml/badge.svg)](https://github.com/bora-yarkin/fast-matter-switch/actions/workflows/ci.yml)
[![Marketplace](https://img.shields.io/badge/Marketplace-custom%20repository-41BDF5.svg)](#install-with-the-marketplace)

A Home Assistant custom integration that reacts to a Matter button **at the first touch**.

The Matter integration reports a button that supports multi-press (the IKEA BILRESA, for example) only after the
double-press window has run out, and it drops the switch's "initial press" event. Press once and the light waits
for the switch to be sure you are not pressing twice. Fast Matter switch listens to the same Matter server
directly and reports every touch the moment the switch sends it.

It works with **any Matter switch or button** (any device with the Matter Generic Switch / Switch cluster): nothing
in it is specific to one brand or model. It has no settings. It also installs a blueprint for Matter dimmers, dials and scroll wheels (see below).

## What you get

For every Matter button, an **event entity** named after it with "fast" added, in the same area as the switch:

| Switch | Event entity | Reports |
|---|---|---|
| IKEA BILRESA, button 1 | `event.<switch name>_button_1_fast` | `press`, `double_press`, `long_press` |

and a bus event, `fast_matter_switch_event`, for automations that need every detail.

- `press` is sent at the first touch, not after the double-press window.
- `double_press` is sent when the switch reports two presses.
- `long_press` is sent when the switch reports a long press.
- The second touch of a double press (and a press a switch reports twice) is **not** reported as a `press`: a touch
  within 800 ms of the previous touch of the same button is treated as the second touch. A deliberate second press
  after more than 800 ms is a new `press`.
- The entity follows the Matter button: it is added when a button appears and removed when the button goes.
- The entity has no device of its own (Home Assistant gives a device to one integration only), so it is listed under
  the entities of the area it starts in.

### Reachable sensors

A battery-powered Matter device (a BILRESA remote, a door sensor) sleeps between presses, so Home Assistant hears
nothing from it for hours and keeps showing it as *available* even when it has left the network. Every such device
(a sleepy end device in the Thread mesh) is pinged through the Matter server every ten minutes and gets a
`binary_sensor.<area>_<device>_reachable`, linked to the Matter device:

- **on** when the device answered its last ping, **off** when it did not (a ping takes several seconds, since the
  device answers when it next polls its parent), and **unavailable** (not off) while the Matter server itself cannot be asked;
- `last_reachable` says when it last answered;
- mains-powered devices, routers and bridges get none; a device that joins later gets one at the next round.

A device that stays off for a while is gone from the network or has a dead battery (the sensor cannot tell which).
Use the sensor in an automation, or in Home Control's device-offline notification.

## Requirements

- Home Assistant with the **Matter** integration set up and working, with a Matter server (the Matter Server app or
  any `python-matter-server`). Fast Matter switch reads the server address from the Matter integration.
- One or more Matter switches or buttons already added to Matter.
- Developed and tested on Home Assistant 2026.10, with IKEA BILRESA buttons. Other switches should work the same way
  because they use the same Matter cluster, but only the BILRESA has been tried on real hardware.

## Install with the Marketplace

Fast Matter switch is not in the Marketplace's default list; add it from its link (Home Assistant 2026.11 and later; older versions use HACS with a custom repository of type **Integration**).

1. In Home Assistant open **Settings, Marketplace**, then **Add from link**.
2. Repository: `https://github.com/bora-yarkin/fast-matter-switch`. Add it.
3. Find **Fast Matter switch** in the Marketplace, download it, and **restart Home Assistant**.
4. Go to **Settings, Devices & services, Add integration**, choose **Fast Matter switch** and confirm. There is nothing
   to configure.

## Install by hand

Copy the folder `custom_components/fast_matter_switch` of this repository into `/config/custom_components/` (so that
`/config/custom_components/fast_matter_switch/manifest.json` exists), restart Home Assistant, and add the integration
as in step 4 above.

## Use it in an automation

### In the automation editor (no YAML)

Add a trigger **Event received**, pick the entity
(for example `event.living_room_remote_button_1_fast`), then the event types you want: `press`, `double_press` or
`long_press`.

### In YAML

```yaml
triggers:
  - trigger: event.received
    target:
      entity_id: event.living_room_remote_button_1_fast
    options:
      event_type: [press]
```

Or, with the bus event, which also carries the node and the press count:

```yaml
triggers:
  - trigger: event
    event_type: fast_matter_switch_event
    event_data:
      entity_id: event.living_room_remote_button_1_fast
      event_type: initial_press
```

(The bus event's `entity_id` is the *Matter integration's own* event entity of the button, not the `_fast` one; look it
up in the event's data in **Developer tools, Events** by listening to `fast_matter_switch_event` and pressing the
button.)

## Blueprint: Matter dimmer, dial or scroll wheel

Fast Matter switch installs a blueprint, **Matter dimmer, dial or scroll wheel**, when it is set up: it appears under
**Settings, Automations, Create automation, Use a blueprint**. The file is
`/config/blueprints/automation/fast_matter_switch/matter_dimmer.yaml`; the integration copies it there each time it starts and
replaces it when it differs, which is how an update reaches you. To change the blueprint, copy the file to another name and edit the
copy. Removing the integration leaves the file where it is, so automations that use it keep working.

It controls lights with any Matter switch that turns or has up and down buttons: an IKEA BILRESA scroll wheel, a rotary dial, a
dimmer with up and down buttons. You give it the switch's Matter device, a text helper to keep the progress of a turn in, and up to
three groups. A group has its own lights and three buttons, given by their number (the number in the Matter button's name,
`Button (3)` is 3; 0 leaves one out): one that turns up (a clockwise turn, or an up button), one that turns down and one that presses.
For each group you choose what a turn changes (brightness, colour temperature or colour) and the step of a notch, what a press does
(toggle, reset the colour temperature, reset the colour) and, if you want, actions for a double press and a long press.

A **BILRESA scroll wheel** shows nine buttons in Home Assistant: three groups of three, chosen with the wheel's group button, which
Home Assistant never sees (only the events of the active group arrive). Buttons 1 to 3 are group 1, 4 to 6 group 2, 7 to 9 group 3, and
the first button of a group is a clockwise turn, the second a counter-clockwise turn and the third a press: those are the numbers the
groups start with. The three groups of the wheel are therefore three groups in the blueprint, each with its own lights and behaviour.
A dimmer with only an up and a down button uses one group and leaves the press button at 0; holding a button does not repeat.

How a turn arrives, as measured on a real wheel: every notch reports its own first touch (`initial_press`) at once. The wheel also
counts the notches itself and batches a fast turn, so its running total (`multi_press_ongoing`, and `multi_press_complete` about a
quarter of a second after the last notch) can be ahead of the first touches seen. The blueprint acts on every first touch as it
arrives and, when a total arrives, acts on the difference.

A light reports its new state a moment after a command, so a step worked out from its state ("up 5 %") can start from an old value
in a fast turn and land below the previous step, like a broken volume knob. The blueprint therefore tracks the value of a turn
itself and sends absolute values (a brightness percentage, a colour temperature, a hue). The progress of the turn (the notches acted
on and the value last set) is kept in a text helper, the blueprint's **Progress helper**: create an `input_text` helper (Settings,
Devices & services, Helpers) of at least 60 characters and use one for each switch. The progress is trusted for the blueprint's **idle
seconds** (2 by default) after it last changed; after that a turn starts again from the light as it reports itself, so a lost report or
a change made elsewhere cannot leave the wheel out of step. A reset press clears it. Without a helper the blueprint still acts, but a
fast turn is counted from the light's own state and can be off.

Things to know:

- A press acts at the first touch, so a double or a long press also toggles once before its own actions run.
- Turning up switches a light that is off on; turning down, and turning the colour temperature or colour, leave a light that is off alone.
- Every light of a group is set to the same value; a turn starts from the group's first light.
- A turn is queued, never dropped, up to 50 events; more than that in one burst is dropped silently.
- The `_fast` event entity cannot do this: it reports only `press` for a turn, and `double_press` for exactly two notches. The
  blueprint listens to the bus event instead.

## The bus event

`fast_matter_switch_event` is fired for every event of the Matter Switch cluster. Its data:

| Field | Meaning |
|---|---|
| `event_type` | `switch_latched`, `initial_press`, `short_release`, `long_press`, `long_release`, `multi_press_ongoing` or `multi_press_complete` |
| `entity_id` | the Matter integration's event entity of the button, or `None` if it has none |
| `device_id` | that entity's device, or `None` |
| `node_id`, `endpoint_id` | where the event came from on the Matter fabric |
| `presses` | the number of presses counted, on `multi_press_ongoing` and `multi_press_complete` |
| `since_last_press_ms` | on `initial_press` only: milliseconds since the same button's previous `initial_press`, `None` the first time |
| `fast_event_type` | `press`, `double_press` or `long_press` when the button's event entity reports something for this event; absent otherwise (the second touch of a double press has none) |
| `position` | on `switch_latched` only: the position a latching switch (a rocker) moved to |

Latching switches (rockers that stay in a position) report `switch_latched` on the bus event only; they get no event
entity yet. That path follows the Matter specification and has not been tried on a real latching switch.

## How it works

- It opens one extra connection to the Matter server the Matter integration already uses, asks for events
  (`start_listening`) and ignores everything that is not a Switch cluster event. The first answer carries every node and
  is a few hundred kilobytes; messages up to 16 MB are accepted.
- If the connection drops it tries again after 1 second, then 2, 4, up to 30 seconds. A connection that held for 30
  seconds or more starts the count again.
- A message it cannot read is logged and skipped; the next one is served.
- It reads the Matter integration's entity registry to find which entity belongs to which button, using the node and
  endpoint in the entity's unique id. If a Home Assistant update changes that id format, buttons are still reported on
  the bus with `entity_id: None` and get no event entity until the integration is updated.
- Nothing leaves your network: the only address it contacts is your Matter server's.

## Troubleshooting

- **The integration says Matter is missing**: set up the Matter integration first.
- **No `_fast` entity for a button**: restart Home Assistant after adding the integration, and check that the Matter
  integration shows an event entity for that button (Settings, Devices & services, Matter).
- **Nothing happens on a press**: enable debug logging for `custom_components.fast_matter_switch` and press the
  button; "Listening to Matter switch events" in the log confirms the connection. Listen to
  `fast_matter_switch_event` in Developer tools, Events to see what arrives.
- **A press is reported as a double press and a press**: report it with the log lines; a switch that reports its first
  press twice is handled by the 800 ms rule.

## Not measured

How many milliseconds this saves compared with the Matter integration's own event depends on the switch.

## Development

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python pytest-homeassistant-custom-component ruff
.venv/bin/python -m pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

The tests run the integration against a real WebSocket server standing in for the Matter server. See
[`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md).

## Licence

GPL-3.0-or-later. See [`LICENSE`](LICENSE).
