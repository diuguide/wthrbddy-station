"""Si7021 I2C sensor, using no-hold measurements with CRC-8 validation.

Protocol and conversions: Silicon Labs Si7021-A20 datasheet, sections 5–5.1.
https://cdn.sparkfun.com/assets/b/1/b/8/5/Si7021-A20.pdf
"""

import utime


def _crc8(data):
    crc = 0
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ (0x31 if crc & 0x80 else 0)) & 0xFF
    return crc


class Si7021:
    def __init__(self, i2c, address=0x40):
        self.i2c = i2c
        self.address = address
        self._temperature = self._humidity = None
        # Allow full-range cold power-up; no device access until measure().
        utime.sleep_ms(80)

    def identify(self):
        """Require a Si7021 model ID and both serial-number CRCs."""
        try:
            self.i2c.writeto(self.address, b'\xfc\xc9')
            data = self.i2c.readfrom(self.address, 6)
            return (len(data) == 6 and data[0] == 0x15 and
                    _crc8(data[:2]) == data[2] and _crc8(data[3:5]) == data[5])
        except OSError:
            return False

    def _read(self, command, delay_ms):
        self.i2c.writeto(self.address, command)
        # No clock stretching while converting. Delays cover maximum conversion
        # times, including the automatic temperature conversion after RH.
        utime.sleep_ms(delay_ms)
        data = self.i2c.readfrom(self.address, 3)
        if len(data) != 3:
            raise OSError('Si7021 incomplete measurement')
        if _crc8(data[:2]) != data[2]:
            raise OSError('Si7021 checksum mismatch')
        # Validate checksum before clearing the two status bits.
        return ((data[0] << 8) | data[1]) & 0xFFFC

    def measure(self):
        self._temperature = self._humidity = None
        humidity_raw = self._read(b'\xf5', 30)
        temperature_raw = self._read(b'\xf3', 15)
        humidity = 125 * humidity_raw / 65536 - 6
        temperature = 175.72 * temperature_raw / 65536 - 46.85
        # The datasheet requires clipping RH conversion overshoot to 0–100%.
        self._humidity = min(100, max(0, humidity))
        self._temperature = temperature

    def temperature(self):
        return self._temperature

    def humidity(self):
        return self._humidity
