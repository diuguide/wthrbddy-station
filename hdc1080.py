"""TI HDC1080 paired 14-bit measurements.

Protocol and conversions: https://www.ti.com/lit/ds/symlink/hdc1080.pdf
Sections 8.5.1.3 and 8.6. This sensor does not provide measurement CRCs.
"""

import utime


class HDC1080:
    def __init__(self, i2c, address=0x40):
        self.i2c = i2c
        self.address = address
        self._temperature = self._humidity = None

    def identify(self):
        try:
            return (self.i2c.readfrom_mem(self.address, 0xFE, 2) == b'\x54\x49' and
                    self.i2c.readfrom_mem(self.address, 0xFF, 2) == b'\x10\x50')
        except OSError:
            return False

    def measure(self):
        self._temperature = self._humidity = None
        # Paired conversion, 14-bit temperature/RH, heater off. Reapply each time
        # so a sensor power cycle can recover without restarting the Pico.
        self.i2c.writeto(self.address, b'\x02\x10\x00')
        self.i2c.writeto(self.address, b'\x00')
        utime.sleep_ms(20)
        data = self.i2c.readfrom(self.address, 4)
        if len(data) != 4 or data[1] & 3 or data[3] & 3:
            raise OSError('HDC1080 invalid measurement')
        temperature_raw = (data[0] << 8) | data[1]
        humidity_raw = (data[2] << 8) | data[3]
        self._temperature = temperature_raw * 165 / 65536 - 40
        self._humidity = humidity_raw * 100 / 65536

    def temperature(self):
        return self._temperature

    def humidity(self):
        return self._humidity
