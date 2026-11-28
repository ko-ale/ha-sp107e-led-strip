# SP107E LED Strip for Home Assistant

**Experimental v0.1.2 — tunable BLE timing and optional status diagnostics.**

A local Bluetooth LE custom integration for SP107E (LED Chord) controllers driving RGBW addressable strips, especially SK6812 RGBW. Uses Home Assistant's Bluetooth integration and compatible connectable ESPHome Bluetooth proxies. No cloud account or internet access is required for control.

This is a focused, preset-oriented alternative to general-purpose LED integrations, not an official vendor integration. RGB-only strips, other controllers, and firmware variants have not been validated.

## Features

- One RGBW light per controller, with Day (RGB white + W), Night (W only), Color and standard Off.
- Independent brightness per preset, saved in Home Assistant configuration storage.
- Serialized BLE sequences; minimal channel changes between known-on presets, with brightness decreases before color changes and increases afterwards.
- 180 ms default packet spacing; configurable from 10–1000 ms in integration options.
- One BLE connection per sequence; bounded retry with the full target preset and disconnect afterwards.
- Multiple manually configured controllers, each with a distinct MAC.
- Config flow in English, Spanish, Russian and Ukrainian.

**Assumed state:** normal operation assumes state from commands; optional diagnostics read actual controller registers but do not override HA state. A successful GATT write (especially write without response) is not proof that the controller applied every command. After restart state is unknown until a command is sent; the last mode and brightness preferences are retained. No automatic light activation on startup. Optimized updates rely on the last successful command in the current HA session. If you control the strip outside HA or power-cycle it, repeat the desired preset to force a full sequence; failed updates invalidate the cached state. Smooth/flash-free switching is a goal, not yet a verified feature: SP107E changes channels with separate commands.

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

## BLE tuning and diagnostics

Use Settings → Devices & services → SP107E LED Strip → Configure. The current delay is retained on upgrade. Changes reload the integration, so the first subsequent request uses a complete preset sequence.

- Start with the existing settings; test 50 ms, then 30 ms, one change at a time.
- Prefer acknowledged BLE writes can be enabled separately (only used if the characteristic supports writes with response). A GATT acknowledgement still does not prove LED output.
- Optional status diagnostics send a read-only status query before and after each command sequence, using the FFE1 notification characteristic. Inspect the light's `ble_diagnostics` attribute for raw controller power, effect, RGB, RGB brightness and white brightness, command count, actual write mode and measured duration. A null status means no valid response; this is not yet verified on all firmware. Disable diagnostics for normal timing measurements.
- Lower delays may cause lost packets. Return to 180 ms if behavior is unreliable. The protocol does not provide a known atomic RGBW update; visible intermediate states are still possible.

## Development

Run protocol tests without HA:

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components tests
```

Integration and real-device tests are still needed. See [CHANGELOG.md](CHANGELOG.md) and [NOTICE.md](NOTICE.md). Report problems without including MAC addresses, IPs or credentials.

## License

MIT; see [LICENSE](LICENSE). Protocol research credits are in [NOTICE.md].

### Experimental power-off preparation (0.1.3)

Enable **Experimental: prepare preset while powered off** in integration options. The experiment reads the actual controller state, writes the preset without Power On only when the controller reports Off, and queries again before sending Power On. If the settings were ignored, the controller became On, or readback was unavailable, the original full sequence is used instead. If the post-power-on readback does not match, the original full sequence is also used. Inspect `ble_diagnostics.prepare_outcome` and `before_power_on`. This adds extra BLE reads and is for testing, not guaranteed seamless operation. Disable the option to revert. No changes to already-on transitions.
