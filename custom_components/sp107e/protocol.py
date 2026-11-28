"""SP107E packets ported from the original Android implementation; see NOTICE.md."""
SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
PACKET_INTERVAL = 0.180
RETRY_INTERVAL = 0.600

def clamp(value: int) -> int:
    return max(0, min(255, int(value)))

def percent_to_byte(percent: int) -> int:
    return int(max(1, min(100, percent)) * 255 / 100 + 0.5)

def packet(a: int, b: int, c: int, opcode: int) -> bytes:
    return bytes((clamp(a), clamp(b), clamp(c), opcode))

def preset(r: int, g: int, b: int, rgb_brightness: int, white: int) -> tuple[bytes, ...]:
    return (
        packet(0, 0, 0, 0xAA),
        packet(0xB5, 0, 0, 0x08),
        packet(r, g, b, 0x0C),
        packet(rgb_brightness, 0, 0, 0x0A),
        packet(white, 0, 0, 0x0B),
    )

def day(level: int) -> tuple[bytes, ...]:
    return preset(255, 255, 255, max(1, clamp(level)), max(1, clamp(level)))

def night(level: int) -> tuple[bytes, ...]:
    return preset(0, 0, 0, 0, max(1, clamp(level)))

def off() -> tuple[bytes, ...]:
    return (packet(0, 0, 0, 0xBB),)

def custom(rgbw: tuple[int, int, int, int], brightness: int) -> tuple[bytes, ...]:
    r, g, b, w = rgbw
    level = max(1, clamp(brightness))
    return preset(r, g, b, level if any((r, g, b)) else 0, int(clamp(w) * level / 255 + 0.5))


def transition(previous: tuple[bytes, ...] | None, target: tuple[bytes, ...]) -> tuple[bytes, ...]:
    """Plan a minimal update between two assumed-on Solid RGBW presets.

    Unknown/off state or an explicit repeated request uses the original full
    sequence, permitting recovery from external changes. A delta is only
    valid after a successful complete sequence in the same HA session.
    Decrease channel brightness before changing color; prepare color before
    increasing RGB brightness. This limits visible intermediate states but
    cannot make separate controller commands atomic.
    """
    if previous is None or previous == target:
        return target
    before = {p[3]: p for p in previous}
    after = {p[3]: p for p in target}
    # Restrict optimization to the known, absolute Solid preset format.
    if set(before) != {0xAA, 0x08, 0x0C, 0x0A, 0x0B} or set(after) != set(before):
        return target
    if before[0xAA] != after[0xAA] or before[0x08] != after[0x08]:
        return target
    changed = {op for op in (0x0A, 0x0B, 0x0C) if before[op] != after[op]}
    decreases = [op for op in (0x0A, 0x0B) if op in changed and after[op][0] < before[op][0]]
    color = [0x0C] if 0x0C in changed else []
    increases = [op for op in (0x0B, 0x0A) if op in changed and op not in decreases]
    return tuple(after[op] for op in decreases + color + increases) or target


STATUS_QUERY = packet(0, 0, 0, 0x02)

def parse_status(first: bytes, second: bytes) -> dict | None:
    """Decode the two 15-byte LED Chord status notifications (see UniLED)."""
    if len(first) != 15 or len(second) != 15 or first[:2] != b"\x00\x01" or second[:2] != b"\x00\x02":
        return None
    data = first[2:] + second[2:]
    return {
        "power": bool(data[0]),
        "effect": data[5],
        "rgb_brightness": data[10],
        "white_brightness": data[11],
        "rgb": list(data[13:16]),
    }


def matches_preset(status: dict | None, target: tuple[bytes, ...], *, power: bool) -> bool:
    """Verify an absolute solid preset against actual controller registers.

    A requested RGB brightness of zero can be clamped to 1 by SP107E;
    accept that only when the requested RGB color is black.
    """
    if status is None or status.get("power") is not power:
        return False
    registers = {p[3]: p for p in target}
    if set(registers) != {0xAA, 0x08, 0x0C, 0x0A, 0x0B}:
        return False
    rgb = list(registers[0x0C][:3])
    level = registers[0x0A][0]
    allowed = (0, 1) if level == 0 and rgb == [0, 0, 0] else (level,)
    return (
        status.get("effect") == registers[0x08][0]
        and status.get("rgb") == rgb
        and status.get("rgb_brightness") in allowed
        and status.get("white_brightness") == registers[0x0B][0]
    )

def prepare_packets(target: tuple[bytes, ...]) -> tuple[bytes, ...]:
    """Set a solid preset without the power-on packet; experimental."""
    registers = {p[3]: p for p in target}
    if set(registers) != {0xAA, 0x08, 0x0C, 0x0A, 0x0B}:
        raise ValueError("Expected an absolute solid preset")
    return tuple(registers[op] for op in (0x08, 0x0A, 0x0C, 0x0B))
