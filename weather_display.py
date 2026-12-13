"""Optional OLED output; failures must never stop the weather station."""

_display = None
_initialized = False

# Columns of a compact 5 x 7 font, with the top pixel in the lowest bit.
# Drawing at 3x size gives 21-pixel-tall readings without another font module.
_LARGE_FONT = {
    "0": b"\x3e\x51\x49\x45\x3e",
    "1": b"\x42\x7f\x40",
    "2": b"\x42\x61\x51\x49\x46",
    "3": b"\x21\x41\x45\x4b\x31",
    "4": b"\x18\x14\x12\x7f\x10",
    "5": b"\x27\x45\x45\x45\x39",
    "6": b"\x3c\x4a\x49\x49\x30",
    "7": b"\x01\x71\x09\x05\x03",
    "8": b"\x36\x49\x49\x49\x36",
    "9": b"\x06\x49\x49\x29\x1e",
    ".": b"\x40",
    "-": b"\x08\x08\x08",
    "°": b"\x07\x05\x07",
    "F": b"\x7f\x09\x09\x09\x01",
    "%": b"\x63\x13\x08\x64\x63",
}


def _draw_large(text, y):
    """Center a reading using 3 x 3 blocks for each font pixel."""
    width = sum(len(_LARGE_FONT[char]) + 1 for char in text) * 3 - 3
    x = (128 - width) // 2
    for char in text:
        for column in _LARGE_FONT[char]:
            for row in range(7):
                if column & (1 << row):
                    _display.fill_rect(x, y + row * 3, 3, 3, 1)
            x += 3
        x += 3


def initialize():
    """Scan and initialize once per boot. Return False if OLED is unavailable."""
    global _display, _initialized
    if _initialized:
        return _display is not None
    _initialized = True

    try:
        import machine

        # GP1 = physical pin 2 (SCL); GP0 = physical pin 1 (SDA).
        # The timeout bounds failed transfers, including a stuck bus.
        i2c = machine.I2C(0, scl=machine.Pin(1), sda=machine.Pin(0),
                          freq=400000, timeout=50000)
        addresses = i2c.scan()
        print("OLED I2C scan:", [hex(address) for address in addresses])
        if 0x3C not in addresses:
            print("OLED not found at 0x3C; continuing without display.")
            return False

        from ssd1306 import SSD1306_I2C

        _display = SSD1306_I2C(128, 64, i2c, addr=0x3C)
        return update()
    except Exception as error:
        _disable(error)
        return False


def _disable(error):
    global _display
    _display = None
    print("OLED disabled until restart:", error)


def message(*lines):
    """Show setup progress using six 16-character rows below the title.

    Wrap long SSIDs instead of drawing outside the screen. Callers keep the
    instructions short enough to fit; no network or sensor work happens here.
    """
    if _display is None:
        return False
    try:
        _display.fill(0)
        _display.text("wthrbddy", 32, 0)
        row = 16
        for line in lines:
            line = str(line)
            # The built-in font supports printable ASCII only.
            line = "".join(char if 32 <= ord(char) <= 126 else "?" for char in line)
            while line and row <= 56:
                _display.text(line[:16], 0, row)
                line = line[16:]
                row += 8
            if row > 56:
                break
        _display.show()
        return True
    except Exception as error:
        _disable(error)
        return False


def update(temperature_f=None, humidity=None, status=None):
    """Render Fahrenheit and humidity from the existing sensor sample."""
    if _display is None:
        return False

    try:
        _display.fill(0)
        title = (status or "wthrbddy")[:16]
        _display.text(title, (128 - len(title) * 8) // 2, 0)
        temperature_text = "--.-°F" if temperature_f is None else "%.1f°F" % temperature_f
        humidity_text = "--.-%" if humidity is None else "%.1f%%" % humidity
        _draw_large(temperature_text, 13)
        _draw_large(humidity_text, 40)
        _display.show()
        return True
    except Exception as error:
        # Do not retry the bus or enter the station's ten-second error sleep.
        _disable(error)
        return False
