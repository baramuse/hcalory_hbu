"""Protocol tests built from real PacketLogger captures (2026-12-04)."""

import importlib.util
import pathlib
import sys
from datetime import datetime

_spec = importlib.util.spec_from_file_location(
    "protocol",
    pathlib.Path(__file__).parents[1] / "custom_components/hcalory_hbu/protocol.py",
)
p = importlib.util.module_from_spec(_spec)
sys.modules["protocol"] = p
_spec.loader.exec_module(p)

h = bytes.fromhex
FRI = datetime(2026, 12, 4, 13, 49, 55)  # Friday


def test_hello_matches_capture():
    assert p.hello() == h("00020001000100 0a0c 0000050100000000 12".replace(" ", ""))


def test_time_sync_matches_capture():
    assert p.time_sync(FRI) == h("000200010001000a050000050d31370502 86".replace(" ", ""))


def test_poll_matches_captures():
    assert p.poll(FRI) == h("000200010001000a0a0000050d31370500 89".replace(" ", ""))
    assert p.poll(datetime(2026, 12, 4, 13, 30, 25)) == h(
        "000200010001000a0a0000050d1e190500 58".replace(" ", "")
    )


def test_info_request_matches_capture():
    assert p.info_request() == h("000200010001000e04000009000000000000000000 0d".replace(" ", ""))


def test_plateau_press_matches_capture():
    assert p.plateau_press() == h(
        "00 02 00 01 00 01 00 0e 04 00 00 09 00 00 00 00 00 00 00 00 09 16".replace(" ", "")
    )


STATUS_C = h(
    "00 01 00 01 00 01 00 23 03 00 00 1e ff ff 01 f4 00 00 00 00 00 00 00 02 01 0e"
    " 00 00 b4 00 00 be 00 00 00 00 00 00 00 00 00 00 97"
)
STATUS_F_E041 = h(
    "00010001000100230300001effff01f400000200ff2900020"
    "10e0002800002940000000001010000000069"
)


def test_status_celsius_no_fault():
    s = p.parse_status(STATUS_C)
    assert (s.voltage, s.body_temp_c, s.ambient_temp_c) == (27.0, 18.0, 19.0)
    assert s.fault is None and not s.unit_fahrenheit and s.plateau_level == 0


def test_status_fahrenheit_with_fault():
    s = p.parse_status(STATUS_F_E041)
    assert s.unit_fahrenheit and s.fault == "E041" and s.plateau_on and s.plateau_level == 2
    assert s.voltage == 27.0
    assert s.body_temp_c == 17.8  # 64.0 °F
    assert s.ambient_temp_c == 18.9  # 66.0 °F


def test_split_reply_plus_status_in_one_notification():
    info = h("000300010001000e08000009004148434330353133e9")
    frames = p.split_frames(info + STATUS_C)
    assert frames == [info, STATUS_C]
    assert p.parse_info(frames[0]) == "AHCC0513"
    assert p.parse_status(frames[1]).voltage == 27.0


def test_bad_checksum_dropped():
    assert p.split_frames(STATUS_C[:-1] + b"\x00") == []
