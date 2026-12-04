"""Persistent BLE connection to an Hcalory HBU heater."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClientWithServiceCache,
    establish_connection,
)

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from . import protocol
from .const import (
    CHAR_UUID,
    FORCE_PUSH_EVERY,
    PLATEAU_MAX_TAPS,
    POLL_INTERVAL,
    RECONNECT_MAX,
    RECONNECT_MIN,
)

_LOGGER = logging.getLogger(__name__)


class HcaloryNotConnected(Exception):
    """No live BLE link to the heater."""


class HcaloryCommandError(Exception):
    """The heater did not react to a command as expected."""


class HcaloryHeater:
    """Keeps a connection open: hello, time sync, then a poll every 3 s.

    The heater only reports while it is polled and drops idle links, so the
    connection is held permanently. While it is held, the Hcalory phone app
    cannot connect.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        name: str,
        on_status: Callable[[protocol.HeaterStatus | None], None],
    ) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self._on_status = on_status
        self._client: BleakClientWithServiceCache | None = None
        self._stop = asyncio.Event()
        self._last_pushed: tuple | None = None
        self._last_push_time = 0.0
        self._write_lock = asyncio.Lock()
        self._status_event = asyncio.Event()
        self.status: protocol.HeaterStatus | None = None
        self.firmware: str | None = None
        self.connected = False

    async def run(self) -> None:
        """Connection loop, runs until stop()."""
        backoff = RECONNECT_MIN
        while not self._stop.is_set():
            try:
                await self._session()
                backoff = RECONNECT_MIN
            except (
                BleakError,
                HcaloryNotConnected,
                TimeoutError,
                asyncio.TimeoutError,
            ) as err:
                _LOGGER.debug("%s: connection error: %s", self.name, err)
            except Exception:  # noqa: BLE001 - keep the loop alive
                _LOGGER.exception("%s: unexpected error", self.name)
            finally:
                await self._disconnect()
            if self._stop.is_set():
                break
            try:
                await asyncio.wait_for(self._stop.wait(), backoff)
            except asyncio.TimeoutError:
                pass
            backoff = min(backoff * 2, RECONNECT_MAX)

    async def stop(self) -> None:
        self._stop.set()
        await self._disconnect()

    async def _session(self) -> None:
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            _LOGGER.debug("%s: not in range of a connectable adapter", self.name)
            return

        lost = asyncio.Event()
        self._client = await establish_connection(
            BleakClientWithServiceCache,
            device,
            self.name,
            disconnected_callback=lambda _c: lost.set(),
            ble_device_callback=lambda: bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            or device,
        )
        self.connected = True
        _LOGGER.debug("%s: connected", self.name)

        await self._client.start_notify(CHAR_UUID, self._handle_notify)
        await self._write(protocol.hello())
        await asyncio.sleep(1)
        await self._write(protocol.time_sync(dt_util.now()))
        await self._write(protocol.info_request())

        while not self._stop.is_set() and not lost.is_set():
            await self._write(protocol.poll(dt_util.now()))
            try:
                await asyncio.wait_for(lost.wait(), POLL_INTERVAL)
            except asyncio.TimeoutError:
                pass
        _LOGGER.debug("%s: session ended", self.name)

    async def _write(self, frame: bytes) -> None:
        if self._client is None or not self.connected:
            raise HcaloryNotConnected(f"{self.name} is not connected")
        async with self._write_lock:
            await self._client.write_gatt_char(CHAR_UUID, frame, response=False)

    async def _next_status(self, timeout: float) -> protocol.HeaterStatus | None:
        self._status_event.clear()
        try:
            await asyncio.wait_for(self._status_event.wait(), timeout)
        except asyncio.TimeoutError:
            return None
        return self.status

    async def press_plateau(self) -> None:
        """One tap on "High Plateau" (moves to the next altitude level)."""
        await self._write(protocol.plateau_press())

    async def set_plateau_level(self, target: int) -> None:
        """Tap until the heater reports `target`, checking the status after
        each tap. If the heater comes back to its starting level without
        passing `target`, that level does not exist: stop there, unchanged."""
        if self.status is None:
            raise HcaloryNotConnected(f"{self.name} has not reported its status yet")
        start = self.status.plateau_level
        for tap in range(PLATEAU_MAX_TAPS):
            if tap and self.status.plateau_level == start:
                raise HcaloryCommandError(
                    f"{self.name} has no plateau level {target}"
                )
            if self.status.plateau_level == target:
                return
            before = self.status.plateau_level
            await self.press_plateau()
            # The heater reports ~1/s; wait for a status that shows the change.
            for _ in range(5):
                status = await self._next_status(2.0)
                if status is not None and status.plateau_level != before:
                    break
            else:
                raise HcaloryCommandError(
                    f"{self.name} did not change plateau level after a tap"
                )
        if self.status.plateau_level != target:
            raise HcaloryCommandError(
                f"{self.name} never reached plateau level {target}"
            )

    async def _disconnect(self) -> None:
        client, self._client = self._client, None
        was_connected, self.connected = self.connected, False
        if client is not None:
            try:
                await client.disconnect()
            except BleakError:
                pass
        if was_connected:
            self._last_pushed = None
            self.status = None
            self._on_status(None)

    def _handle_notify(self, _char: BleakGATTCharacteristic, data: bytearray) -> None:
        for frame in protocol.split_frames(bytes(data)):
            if (status := protocol.parse_status(frame)) is not None:
                self.status = status
                self._status_event.set()
                self._maybe_push(status)
            elif (fw := protocol.parse_info(frame)) is not None:
                self.firmware = fw
            else:
                _LOGGER.debug("%s: unhandled frame %s", self.name, frame.hex(" "))

    def _maybe_push(self, status: protocol.HeaterStatus) -> None:
        """The heater reports about once a second; only push changes (plus a
        heartbeat) to keep the recorder quiet."""
        key = (
            status.voltage,
            status.body_temp_c,
            status.ambient_temp_c,
            status.fault_code,
            status.plateau_level,
            status.plateau_on,
        )
        now = time.monotonic()
        if key != self._last_pushed or now - self._last_push_time > FORCE_PUSH_EVERY:
            self._last_pushed = key
            self._last_push_time = now
            self._on_status(status)
