"""Preset-first RGBW light. State is assumed, not read back from SP107E."""
import asyncio
from homeassistant.components.light import (
    ATTR_BRIGHTNESS, ATTR_EFFECT, ATTR_RGBW_COLOR, ColorMode, LightEntity, LightEntityFeature,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.exceptions import HomeAssistantError
from . import DOMAIN
from . import protocol
from .transport import send_packets

async def async_setup_entry(hass, entry, async_add_entities):
    address = entry.data["address"]
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    saved = await store.async_load() or {}
    options = {**entry.data, **entry.options}
    async_add_entities([SP107E(
        address, entry.title, options.get("packet_delay_ms", 180) / 1000,
        store, saved, options.get("write_with_response", False),
        options.get("diagnostic_status", False),
        options.get("prepare_while_off", False),
    )])

class SP107E(LightEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_assumed_state = True
    _attr_supported_color_modes = {ColorMode.RGBW}
    _attr_color_mode = ColorMode.RGBW
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_effect_list = ["Day", "Night", "Color"]
    _attr_is_on = None

    def __init__(self, address, name, packet_delay, store, saved, write_with_response=False, diagnostic_status=False, prepare_while_off=False):
        self._address = address
        self._packet_delay = packet_delay
        self._write_with_response = write_with_response
        self._diagnostic_status = diagnostic_status
        self._prepare_while_off = prepare_while_off
        self._store = store
        self._lock = asyncio.Lock()
        self._last_packets = None
        self._attr_unique_id = address
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)}, name=name,
            manufacturer="LED Chord", model="SP107E",
        )
        self._levels = {
            "Day": max(1, protocol.clamp(saved.get("Day", 255))),
            "Night": max(1, protocol.clamp(saved.get("Night", 20))),
            "Color": max(1, protocol.clamp(saved.get("Color", 255))),
        }
        self._last_mode = saved.get("last_mode", "Day")
        if self._last_mode not in self._levels:
            self._last_mode = "Day"
        self._custom_color = tuple(saved.get("custom_color", (255, 0, 0, 0)))
        self._attr_effect = None
        self._attr_brightness = None
        self._attr_rgbw_color = None

    async def _send(self, packets, *, recovery_packets=None, prepare_while_off=False):
        try:
            result = await send_packets(
                self.hass, self._address, packets, self._packet_delay,
                recovery_packets=recovery_packets,
                write_with_response=self._write_with_response,
                diagnostic_status=self._diagnostic_status,
                prepare_while_off=prepare_while_off,
            )
            if self._diagnostic_status or prepare_while_off:
                self._attr_extra_state_attributes = {"ble_diagnostics": result}
        except (HomeAssistantError, asyncio.CancelledError):
            # A partially delivered sequence cannot be represented as a known state.
            self._last_packets = None
            self._attr_extra_state_attributes = None
            self._attr_is_on = None
            self._attr_effect = None
            self._attr_brightness = None
            self._attr_rgbw_color = None
            self.async_write_ha_state()
            raise

    async def async_turn_on(self, **kwargs):
        async with self._lock:
            mode = kwargs.get(ATTR_EFFECT, self._last_mode)
            rgbw = kwargs.get(ATTR_RGBW_COLOR)
            if rgbw is not None and ATTR_EFFECT not in kwargs:
                mode = "Color"
            if mode not in self._levels:
                raise HomeAssistantError(f"Unknown SP107E effect: {mode}")
            level = max(1, protocol.clamp(kwargs.get(ATTR_BRIGHTNESS, self._levels[mode])))
            if mode == "Day":
                color = (255, 255, 255, 255)
                packets = protocol.day(level)
            elif mode == "Night":
                color = (0, 0, 0, 255)
                packets = protocol.night(level)
            else:
                color = tuple(rgbw) if rgbw is not None else self._custom_color
                packets = protocol.custom(color, level)
            previous = self._last_packets if self._attr_is_on is True else None
            planned = protocol.transition(previous, packets)
            await self._send(planned, recovery_packets=packets,
                             prepare_while_off=self._prepare_while_off and self._attr_is_on is not True)
            self._last_packets = packets
            self._levels[mode] = level
            self._last_mode = mode
            if mode == "Color":
                self._custom_color = color
            self._attr_is_on = True
            self._attr_effect = mode
            self._attr_brightness = level
            self._attr_rgbw_color = color
            self.async_write_ha_state()
            await self._store.async_save({**self._levels, "last_mode": mode, "custom_color": self._custom_color})

    async def async_turn_off(self, **kwargs):
        async with self._lock:
            await self._send(protocol.off())
            self._last_packets = None
            self._attr_is_on = False
            self.async_write_ha_state()
