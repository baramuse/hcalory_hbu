"""Constants for the Hcalory HBU integration."""

DOMAIN = "hcalory_hbu"

SERVICE_UUID = "0000bd39-0000-1000-8000-00805f9b34fb"
# All traffic (writes and notifications) goes through BDF8 (ATT handle 0x0005).
CHAR_UUID = "0000bdf8-0000-1000-8000-00805f9b34fb"

POLL_INTERVAL = 3.0  # seconds, same as the Hcalory app
FORCE_PUSH_EVERY = 60.0  # push unchanged status to HA at most this often
# Altitude levels seen so far: 0 (off), 2, 3, 4, 5. Level 1 is assumed.
PLATEAU_LEVELS = (0, 1, 2, 3, 4, 5)
PLATEAU_MAX_TAPS = len(PLATEAU_LEVELS) + 1
RECONNECT_MIN = 5.0
RECONNECT_MAX = 120.0

FAULTS = {
    41: "Fuel pump open circuit",
}
