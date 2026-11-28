"""Manual setup for SP107E controllers. No personal defaults or cloud."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from . import DOMAIN

class SP107EConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SP107EOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input["address"].strip().upper()
            if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
                errors["address"] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                name = user_input["name"].strip() or "SP107E LED Strip"
                return self.async_create_entry(title=name, data={
                    "address": address, "packet_delay_ms": user_input["packet_delay_ms"]
                })
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required("name", default="SP107E LED Strip"): str,
                vol.Required("address"): str,
                vol.Required("packet_delay_ms", default=180): vol.All(vol.Coerce(int), vol.Range(min=10, max=1000)),
            }),
            errors=errors,
        )


class SP107EOptionsFlow(config_entries.OptionsFlow):
    """Tune BLE transport without changing controller identity."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        defaults = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required("packet_delay_ms", default=defaults.get("packet_delay_ms", 180)): vol.All(vol.Coerce(int), vol.Range(min=10, max=1000)),
                vol.Required("write_with_response", default=defaults.get("write_with_response", False)): bool,
                vol.Required("diagnostic_status", default=defaults.get("diagnostic_status", False)): bool,
                vol.Required("prepare_while_off", default=defaults.get("prepare_while_off", False)): bool,
            }),
        )
