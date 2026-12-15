"""Select a sensor with the same measure/temperature/humidity API."""

import config


def create_sensor():
    from machine import Pin

    if config.SENSOR_TYPE == 'dht22':
        import dht
        return dht.DHT22(Pin(config.DHT_PIN))
    if config.SENSOR_TYPE in ('si7021', 'hdc1080', 'auto_i2c'):
        from machine import I2C
        from si7021 import Si7021
        # A separate bus leaves the OLED's GP0/GP1 wiring unchanged.
        bus = I2C(config.SENSOR_I2C_ID, sda=Pin(config.SENSOR_SDA_PIN),
                  scl=Pin(config.SENSOR_SCL_PIN), freq=400000, timeout=50000)
        # Si7021's startup delay also covers HDC1080's 15 ms startup time.
        si = Si7021(bus)
        if config.SENSOR_TYPE == 'si7021' or (config.SENSOR_TYPE == 'auto_i2c' and si.identify()):
            print('Sensor: Si7021')
            return si
        from hdc1080 import HDC1080
        hdc = HDC1080(bus)
        if hdc.identify():
            print('Sensor: HDC1080')
            return hdc
        raise OSError('No supported Si7021/HDC1080 sensor detected')
    raise ValueError('Unknown sensor type: %s' % config.SENSOR_TYPE)
