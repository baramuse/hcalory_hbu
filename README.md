# Hcalory HBU diesel heater — Home Assistant (BLE)

Local Bluetooth integration for the Hcalory **HBU-3** diesel heater (firmware `AHCC0513`), built from a reverse-engineered protocol. No cloud, no ESP32: it uses Home Assistant's own Bluetooth (local adapter or ESPHome Bluetooth proxies with active connections).

**Status (v0.2.0):** monitoring + High plateau control. Heating on/off, setpoint and mode will come once those commands are captured on an installed heater.

## Entities
| Entity | Notes |
|---|---|
| Supply voltage | V |
| Heater body temperature | °C (converted if the heater is set to °F) |
| Ambient temperature | °C |
| Fault | `OK`, or e.g. `E041 Fuel pump open circuit` |
| Problem | on when a fault code is present |
| Connected | diagnostic, BLE link state |
| High plateau (select) | Off / 1–5. The heater only has a "next level" command, so the integration taps until the status shows the chosen level, and stops back at the starting level if a level does not exist |
| High plateau next level (button) | One tap, same as the app |
| Firmware | diagnostic |
| Raw status frame | diagnostic, disabled by default (for decoding new fields) |

## Install
- **Marketplace:** add this repository as a custom repository (category *Integration*), download, restart HA.
- **Manual:** copy `custom_components/hcalory_hbu` into `/config/custom_components/`, restart HA.

The heater is then discovered automatically (service `BD39` / name `Heater…`). Close the Hcalory app first: the heater accepts one connection at a time, and while HA holds it the app cannot connect.

## Requirements
- A **connectable** Bluetooth path to the heater: the HA host's adapter, or an ESPHome Bluetooth proxy with `active: true`. Shelly BLE proxies are passive-only and cannot be used.
- The heater sends 43-byte notifications, so the link needs an MTU above 23. BlueZ and ESPHome negotiate this automatically.

## Protocol
Full notes in [PROTOCOL.md](PROTOCOL.md). Summary: service `BD39`, all traffic on characteristic `BDF8` (write without response + notify). Frame: `00 <dir> 00 01 00 01 00 <cmd:2> <body> <checksum>`, checksum = sum of bytes from offset 8, & 0xFF. On connect: hello `0a0c`, time sync `0a05`, info request `0e04`, then poll `0a0a` every 3 s.

## Debug
```yaml
logger:
  logs:
    custom_components.hcalory_hbu: debug
```
Unknown frames are logged at debug level.

## Tests
`python -m pytest tests` — protocol tests built from real captures.
