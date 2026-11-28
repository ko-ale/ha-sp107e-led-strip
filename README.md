# SP107E LED Strip for Home Assistant

**Experimental v0.1.1 — optimized transitions; hardware validation of this update pending.**

A local Bluetooth LE custom integration for SP107E (LED Chord) controllers driving RGBW addressable strips, especially SK6812 RGBW. Uses Home Assistant's Bluetooth integration and compatible connectable ESPHome Bluetooth proxies. No cloud account or internet access is required for control.

This is a focused, preset-oriented alternative to general-purpose LED integrations, not an official vendor integration. RGB-only strips, other controllers, and firmware variants have not been validated.

## Features

- One RGBW light per controller, with Day (RGB white + W), Night (W only), Color and standard Off.
- Independent brightness per preset, saved in Home Assistant configuration storage.
- Serialized BLE sequences; minimal channel changes between known-on presets, with brightness decreases before color changes and increases afterwards.
- 180 ms default packet spacing (configurable at setup); unchanged in this update.
- One BLE connection per sequence; bounded retry with the full target preset and disconnect afterwards.
- Multiple manually configured controllers, each with a distinct MAC.
- Config flow in English, Spanish, Russian and Ukrainian.

**Assumed state:** the integration does not read back actual LED state. A successful GATT write (especially write without response) is not proof that the controller applied every command. After restart state is unknown until a command is sent; the last mode and brightness preferences are retained. No automatic light activation on startup. Optimized updates rely on the last successful command in the current HA session. If you control the strip outside HA or power-cycle it, repeat the desired preset to force a full sequence; failed updates invalidate the cached state. Smooth/flash-free switching is a goal, not yet a verified feature: SP107E changes channels with separate commands.

## Installation

### Home Assistant Marketplace / HACS

Target version: Home Assistant 2026.11 or newer. Older versions are not tested.

1. In Marketplace, use **Add from link** with this repository URL (integration category in HACS custom repositories).
2. Install the integration and restart Home Assistant.
3. Go to Settings → Devices & services → Add integration → **SP107E LED Strip**.
4. Enter the controller's own Bluetooth MAC address, an optional friendly name, and packet delay (start with 180 ms).
5. Ensure a connectable Bluetooth adapter/proxy is within reach. Close LED Chord and disable competing integrations (including UniLED) and persistent phone auto-connect before testing.

This repository is not yet listed in the official catalog. Custom-repository installation through Marketplace has been verified on one HA instance; HACS has not been separately tested. Automatic discovery is not enabled because the FFE0 service is shared by unrelated devices.

### Manual install

Copy `custom_components/sp107e` to `<HA config>/custom_components/sp107e`, restart HA, then add the integration as above. No configuration.yaml changes needed.

### Example actions

Replace the example entity ID with the entity created by your instance.

```yaml
action: light.turn_on
target:
  entity_id: light.sp107e_led_strip
data:
  effect: Day
  brightness_pct: 100
```

```yaml
action: light.turn_on
target:
  entity_id: light.sp107e_led_strip
data:
  effect: Night
  brightness_pct: 8
```

```yaml
action: light.turn_off
target:
  entity_id: light.sp107e_led_strip
```

Omit brightness to reuse the last saved brightness for that effect. Color mode is a provisional RGBW mapping; verify visually before relying on it.

## Migration from UniLED

Disable (do not delete) the existing UniLED entry, test Day/Night/Off repeatedly and compare actual light output. Migrate existing scripts and dashboards only once the new entity works reliably. Roll back by disabling SP107E and re-enabling UniLED.

## Development

Run protocol tests without HA:

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components tests
```

Integration and real-device tests are still needed. See [CHANGELOG.md](CHANGELOG.md) and [NOTICE.md](NOTICE.md). Report problems without including MAC addresses, IPs or credentials.

## License

MIT; see [LICENSE](LICENSE). Protocol research credits are in [NOTICE.md].
