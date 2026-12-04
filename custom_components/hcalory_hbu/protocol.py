"""Hcalory HBU-3 BLE protocol (reverse-engineered, see README).

Pure Python, no Home Assistant imports, so it can be unit-tested on its own.

Frame layout:
    [0]      0x00
    [1]      direction: 0x02 app->heater, 0x01 heater status, 0x03 heater reply
    [2..6]   00 01 00 01 00
    [7..8]   command (2 bytes)
    [9..n-2] body
    [n-1]    checksum = sum(frame[8:n-1]) & 0xFF
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

DIR_APP = 0x02
DIR_STATUS = 0x01
DIR_REPLY = 0x03

_HEADER_TAIL = bytes.fromhex("0001000100")

CMD_HELLO = bytes.fromhex("0a0c")
CMD_TIME_SYNC = bytes.fromhex("0a05")
CMD_POLL = bytes.fromhex("0a0a")
CMD_INFO = bytes.fromhex("0e04")
CMD_STATUS = bytes.fromhex("2303")
CMD_INFO_REPLY = bytes.fromhex("0e08")

STATUS_LEN = 43


def checksum(frame_without_checksum: bytes) -> int:
    """Sum of every byte from offset 8 (second command byte) to the end."""
    return sum(frame_without_checksum[8:]) & 0xFF


def build_frame(cmd: bytes, body: bytes) -> bytes:
    """Build an app->heater frame."""
    raw = bytes([0x00, DIR_APP]) + _HEADER_TAIL + cmd + body
    return raw + bytes([checksum(raw)])


def _clock(now: datetime) -> bytes:
    # Byte before HH is 0x05 in every captured frame; byte after SS was 0x05 on a
    # Friday, so it is assumed to be the ISO weekday. Only used for the heater's
    # own clock (timers), never for control.
    return bytes([0x05, now.hour, now.minute, now.second, now.isoweekday()])


def hello() -> bytes:
    return build_frame(CMD_HELLO, bytes.fromhex("0000050100000000"))


def time_sync(now: datetime) -> bytes:
    return build_frame(CMD_TIME_SYNC, b"\x00\x00" + _clock(now) + b"\x02")


def poll(now: datetime) -> bytes:
    return build_frame(CMD_POLL, b"\x00\x00" + _clock(now) + b"\x00")


def info_request() -> bytes:
    return build_frame(CMD_INFO, bytes.fromhex("000009") + bytes(9))


def plateau_press() -> bytes:
    """Same frame the app sends for each "High Plateau" tap.

    It carries no target value: each tap moves the heater to the next altitude
    level (captured: 2 -> 3 -> 4 -> 5 -> 0).
    """
    return build_frame(CMD_INFO, bytes.fromhex("000009") + bytes(8) + b"\x09")


def split_frames(data: bytes) -> list[bytes]:
    """Split one notification into frames (a notification can hold several).

    A frame starts with 00 <dir> 00 01 00 01 00. Candidates whose checksum does
    not match are dropped.
    """
    starts = [
        i
        for i in range(len(data) - 8)
        if data[i] == 0x00
        and data[i + 1] in (DIR_STATUS, DIR_REPLY, DIR_APP)
        and data[i + 2 : i + 7] == _HEADER_TAIL
    ]
    frames: list[bytes] = []
    for n, start in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(data)
        frame = data[start:end]
        if len(frame) >= 10 and checksum(frame[:-1]) == frame[-1]:
            frames.append(frame)
    return frames


@dataclass(frozen=True)
class HeaterStatus:
    voltage: float
    body_temp_c: float
    ambient_temp_c: float
    fault_code: int
    plateau_level: int
    plateau_on: bool
    unit_fahrenheit: bool
    raw: bytes

    @property
    def fault(self) -> str | None:
        return None if self.fault_code == 0 else f"E{self.fault_code:03d}"


def _temp_c(value: int, fahrenheit: bool) -> float:
    t = value / 10
    return round((t - 32) * 5 / 9, 1) if fahrenheit else t


def parse_status(frame: bytes) -> HeaterStatus | None:
    """Decode a 23 03 status frame, or return None if it is not one."""
    if len(frame) != STATUS_LEN or frame[1] != DIR_STATUS or frame[7:9] != CMD_STATUS:
        return None
    fahrenheit = frame[37] == 1
    return HeaterStatus(
        voltage=int.from_bytes(frame[24:26], "big") / 10,
        body_temp_c=_temp_c(int.from_bytes(frame[27:29], "big", signed=True), fahrenheit),
        ambient_temp_c=_temp_c(int.from_bytes(frame[30:32], "big", signed=True), fahrenheit),
        fault_code=frame[21],
        plateau_level=frame[18],
        plateau_on=frame[36] == 1,
        unit_fahrenheit=fahrenheit,
        raw=bytes(frame),
    )


def parse_info(frame: bytes) -> str | None:
    """Decode the device-info reply (0e 08 … 09 00 "AHCC0513")."""
    if frame[1] != DIR_REPLY or frame[7:9] != CMD_INFO_REPLY or len(frame) < 14:
        return None
    return frame[13:-1].decode("ascii", errors="ignore").strip("\x00") or None
