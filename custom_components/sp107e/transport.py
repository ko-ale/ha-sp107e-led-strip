"""One-shot BLE transport. Never reuse a client across connections."""
import asyncio
import logging
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.exceptions import HomeAssistantError
from .protocol import SERVICE_UUID, WRITE_UUID, PACKET_INTERVAL, RETRY_INTERVAL

_LOGGER = logging.getLogger(__name__)

async def send_packets(hass, address: str, packets: tuple[bytes, ...], packet_delay: float = PACKET_INTERVAL, *, recovery_packets: tuple[bytes, ...] | None = None) -> None:
    """Send the initial plan; retry using the full absolute-state sequence."""
    last_error = None
    recovery = packets if recovery_packets is None else recovery_packets
    for attempt in range(2):
        client = None
        try:
            async with asyncio.timeout(20):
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
                response = "write-without-response" not in char.properties
                if response and "write" not in char.properties:
                    raise HomeAssistantError("SP107E characteristic is not writable")
                for payload in (packets if attempt == 0 else recovery):
                    await client.write_gatt_char(char, payload, response=response)
                    await asyncio.sleep(packet_delay)
                return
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
