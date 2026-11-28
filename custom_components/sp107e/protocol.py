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
