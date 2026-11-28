# Changelog

## 0.1.3 — experimental

- Opt-in power-off preparation with controller status checks before and after Power On.
- Fall back to the standard sequence if preparation cannot be verified.
- Accept the observed RGB brightness floor of 1 for black RGB when validating Night.
- Keep already-on transitions unchanged.

## 0.1.2 — experimental

- Options flow for packet delay (10–1000 ms), preference for acknowledged writes, and optional read-only controller status diagnostics.
- Keep prior transport settings on update. Reload on options changes without re-adding controllers.
- Expose before/after controller register snapshots and measured write duration when diagnostics are enabled.
- Add protocol tests for the status query and notification parser.
- Real-device validation required; no claim of atomic RGBW transitions.

## 0.1.1 — experimental

- Skip redundant Power On and Solid Effect commands between known-on presets.
- Send only changed RGB/white channel registers; dim before changing color and prepare color before increasing RGB brightness.
- Keep the original full sequence after restart, Off, or a repeated identical request.
- Retry failed partial updates using the complete target preset, and invalidate assumed state on failure or cancellation.
- Add regression tests for transition ordering and target register convergence.
- Keep packet spacing at 180 ms; real-device validation remains pending.

## 0.1.0 — experimental

- Initial public version of the SP107E RGBW integration.
- Manual configuration with no device-specific defaults.
- Day/Night/Color presets, persisted brightness, serialized BLE sequences and retries.
- Localized setup and repository layout for custom installation.
- Protocol tests; hardware and marketplace installation remain to be validated.
