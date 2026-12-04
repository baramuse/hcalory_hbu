# Hcalory HBU-3 — BLE protocol notes (reverse-engineered)

Heater: Hcalory HBU-3, 12V/24V (24V: 6 A), FCC ID 2BH6S-HC2. Firmware/model string reported: `AHCC0513`.
Advertised name: `Heater` + 4 digits. Advertisement: 16-bit service list (incomplete) `0xBD39`; manufacturer ID 0x0110, payload `01 03 00 03 06 BD BD 02` + device MAC.

## GATT / connection
- Service `BD39`: `BDF7` (no descriptors, unused), `BDF8` (CCCD present)
- All traffic on the `BDF8` value handle: the app writes with Write Command (no response), the heater answers with Notifications. The app writes `01 00` to the CCCD.
- **No pairing, no SMP, no auth.** App sequence on connect: MTU request (527, heater answers 247) → enable notifications → hello → time sync → poll every ~3 s.
- The heater drops the link if it is not polled.
- One notification can carry two frames back to back, so the parser splits on the `00 0x 00 01 00 01 00` header.

## Frame format
```
[0]      00
[1]      02 = app→heater, 01 = heater status, 03 = heater reply/ack
[2..6]   00 01 00 01 00
[7..8]   command (2 bytes)
[9..n-2] body
[n-1]    checksum = sum(bytes[8 .. n-2]) & 0xFF   (verified on every captured frame)
```

### App → heater
| Cmd | Example frame | Meaning |
|---|---|---|
| 0A 0C | `00 02 00 01 00 01 00 0a 0c 00 00 05 01 00 00 00 00 12` | Hello, first frame after connect. Reply `03 … 0b 0c 00 00 06 01 00 00 00 00 01 14` |
| 0A 05 | `… 0a 05 00 00 05 HH MM SS WD 02 CK` | Time sync (local time; WD assumed ISO weekday). Reply `03 … 0a 05 …` echo |
| 0A 0A | `… 0a 0a 00 00 05 HH MM SS WD 00 CK` | Poll + clock, every ~3 s (keep-alive) |
| 0E 04 / 09 / 00 | `… 0e 04 00 00 09 00×9 0d` | Query device info → reply `03 … 0e 08 00 00 09 00 "AHCC0513" e9` |
| 0E 04 / 09 / arg 09 | `… 0e 04 00 00 09 00×8 09 16` | "High Plateau" tap: no target value, each tap moves to the next altitude level (captured 2→3→4→5→0) |
| 07 0B | `… 07 0b 00 00 02 02 00 0f` | Unknown query, sent by the app at connect |
| 06 08 | `… 06 08 00 00 01 00 09` | Unknown query, sent by the app at connect |

### Heater → app status (cmd 23 03, 43 bytes, ~1/s)
Example (no fault, °C): `00 01 00 01 00 01 00 23 03 00 00 1e ff ff 01 f4 00 00 00 00 00 00 00 02 01 0e 00 00 b4 00 00 be 00 00 00 00 00 00 00 00 00 00 97`

| Offset | Meaning |
|---|---|
| 18 | altitude/plateau level (cycled 2→3→4→5→0 with High Plateau presses), hypothesis |
| 20 | ff with fault, 00 without |
| 21 | fault code (0x29 = E041 fuel pump open circuit) |
| 24–25 | supply voltage ×10 (0x010E = 27.0 V) |
| 27–28 | heater body temp ×10, in app unit (0x00B4 = 18.0 °C; 0x0280 = 64.0 °F) |
| 30–31 | ambient temp ×10, in app unit (0x00BE = 19.0 °C; 0x0294 = 66.0 °F) |
| 36 | plateau mode on/off |
| 37 | temperature unit: 1 = °F, 0 = °C |
| 11, 12–13, 14–15 (0x01F4 = 500), 22–23 | unknown (running state / setpoint likely here once the heater runs) |

## Still to capture (needs an installed, fuelled heater)
- Heating on / off, Blow Wind, setpoint +/−, Mode Change, Auto Start-Stop
- Status frame while running (state, setpoint, gear, pump frequency)
