# Configuration constants for the weather station
# Shared across all modules to reduce memory usage

# Station profile (overridden by tools/deploy.py --station-id).
STATION_ID = 1

# Hardware pin assignments
# Station 4: physical pin 19, button return to GND on physical pin 18.
# Other stations: physical pin 22, button return to GND.
BUTTON_PIN = 14 if STATION_ID == 4 else 17
DHT_PIN = 15
# Si7021 uses the opposite side of the Pico; OLED stays on GP0/GP1.
SENSOR_I2C_ID = 1
SENSOR_SDA_PIN = 26
SENSOR_SCL_PIN = 27

# Network settings
AP_SSID = "wthrbddy setup"
AP_PASSWORD = "12345678"
BASE_URL = "https://intense-idea-281222.ue.r.appspot.com/inbound/"
SENSOR_TYPE = 'auto_i2c' if STATION_ID in (3, 4) else 'dht22'
MAX_TEMPERATURE_C = 80 if SENSOR_TYPE == 'dht22' else 125

# Timing constants
CLICK_TIMEOUT = 1000  # milliseconds
LONG_PRESS_TIME = 10000  # milliseconds

# File names
CREDENTIALS_FILE = 'wifi_credentials.json'

# Sensor reads and uploads have separate schedules (milliseconds).
SAMPLE_INTERVAL_MS = 2000  # Both sensors; DHT22 requires at least 2s.
UPLOAD_INTERVAL_MS = 5000
UPLOAD_RETRY_MS = 10000
MAX_UPLOAD_RETRY_MS = 60000
WIFI_RETRY_MS = 30000
HTTP_TIMEOUT = 5  # Socket operations; DNS/TLS timing also depends on firmware.
SETUP_CLIENT_TIMEOUT = 5
SETUP_REQUEST_TIMEOUT_MS = 10000
