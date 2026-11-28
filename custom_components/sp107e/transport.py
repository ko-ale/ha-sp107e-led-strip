"""One-shot BLE transport. Never reuse a client across connections."""
import asyncio
import logging
from time import monotonic
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.exceptions import HomeAssistantError
from .protocol import SERVICE_UUID, WRITE_UUID, PACKET_INTERVAL, RETRY_INTERVAL, STATUS_QUERY, parse_status, matches_preset, prepare_packets

_LOGGER = logging.getLogger(__name__)

async def _read_status(client, char, response: bool) -> dict | None:
    """Best-effort diagnostic query; not required for ordinary operation."""
    first = None
    status = None
    ready = asyncio.Event()

    def receive(_sender, data):
        nonlocal first, status
        data = bytes(data)
        if len(data) != 15:
            return
        if data[:2] == b"\x00\x01":
            first = data
        elif data[:2] == b"\x00\x02" and first is not None:
            status = parse_status(first, data)
            first = None
            if status is not None:
                ready.set()

    if not ({"notify", "indicate"} & set(char.properties)):
        return None
    subscribed = False
    try:
        async with asyncio.timeout(3):
            await client.start_notify(char, receive)
            subscribed = True
            await client.write_gatt_char(char, STATUS_QUERY, response=response)
            await ready.wait()
        return status
    except (BleakError, OSError, TimeoutError) as err:
        _LOGGER.debug("SP107E diagnostic query unavailable (%s)", type(err).__name__)
        return None
    finally:
        if subscribed:
            try:
                async with asyncio.timeout(2):
                    await client.stop_notify(char)
            except (BleakError, OSError, TimeoutError):
                _LOGGER.debug("SP107E diagnostic unsubscribe failed")

async def send_packets(
    hass, address: str, packets: tuple[bytes, ...],
    packet_delay: float = PACKET_INTERVAL, *,
    recovery_packets: tuple[bytes, ...] | None = None,
    write_with_response: bool = False,
    diagnostic_status: bool = False,
    prepare_while_off: bool = False,
) -> dict:
    """Send the initial plan; retry using the full absolute-state sequence."""
    last_error = None
    recovery = packets if recovery_packets is None else recovery_packets
    for attempt in range(2):
        client = None
        try:
            async with asyncio.timeout(45 if prepare_while_off else (30 if diagnostic_status else 20)):
                device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
                if device is None:
                    raise HomeAssistantError("SP107E is not visible to a connectable Bluetooth proxy")
                client = await establish_connection(
                    BleakClientWithServiceCache, device, "SP107E", max_attempts=2
                )
                service = client.services.get_service(SERVICE_UUID)
                char = service.get_characteristic(WRITE_UUID) if service else None
                if char is None:
                    raise HomeAssistantError("SP107E FFE1 characteristic was not found")
                can_ack = "write" in char.properties
                can_unack = "write-without-response" in char.properties
                if not (can_ack or can_unack):
                    raise HomeAssistantError("SP107E characteristic is not writable")
                response = can_ack and (write_with_response or not can_unack)
                inspect = diagnostic_status or prepare_while_off
                before = await _read_status(client, char, response) if inspect else None
                payloads = packets if attempt == 0 else recovery
                prepared = None
                outcome = "not_attempted"
                sent = 0
                write_elapsed = 0.0

                async def write(sequence):
                    nonlocal sent, write_elapsed
                    start = monotonic()
                    for payload in sequence:
                        await client.write_gatt_char(char, payload, response=response)
                        sent += 1
                        await asyncio.sleep(packet_delay)
                    write_elapsed += monotonic() - start

                # Only experiment on a confirmed-off controller and a complete
                # target preset. Never assume commands are accepted while off.
                if prepare_while_off and attempt == 0 and before is not None and before["power"] is False:
                    target = recovery
                    await write(prepare_packets(target))
                    prepared = await _read_status(client, char, response)
                    if matches_preset(prepared, target, power=False):
                        outcome = "prepared_while_off"
                        await write((target[0],))
                    else:
                        outcome = "fallback"
                        await write(target)
                else:
                    await write(payloads)
                after = await _read_status(client, char, response) if inspect else None
                if outcome == "prepared_while_off" and not matches_preset(after, recovery, power=True):
                    outcome = "fallback_after_power_on"
                    await write(recovery)
                    after = await _read_status(client, char, response)
                duration_ms = round(write_elapsed * 1000)
                return {
                    "packet_count": sent,
                    "prepare_outcome": outcome,
                    "before_power_on": prepared,
                    "packet_delay_ms": round(packet_delay * 1000),
                    "write_with_response": response,
                    "write_duration_ms": duration_ms,
                    "attempt": attempt + 1,
                    "before": before,
                    "after": after,
                }
        except (BleakError, OSError, TimeoutError, HomeAssistantError) as err:
            last_error = err
            _LOGGER.warning("SP107E sequence attempt %s failed (%s)", attempt + 1, type(err).__name__)
        finally:
            if client is not None:
                try:
                    async with asyncio.timeout(5):
                        await client.disconnect()
                except (BleakError, OSError, TimeoutError):
                    _LOGGER.warning("SP107E disconnect failed", exc_info=True)
        if attempt == 0:
            await asyncio.sleep(RETRY_INTERVAL)
    raise HomeAssistantError("SP107E command sequence failed") from last_error
