# Configuration constants for the weather station
# Shared across all modules to reduce memory usage

# Hardware pin assignments
BUTTON_PIN = 17
LED_PIN = 16
DHT_PIN = 15

# Network settings
AP_SSID = "wthrbddy setup"
AP_PASSWORD = "12345678"
BASE_URL = "https://intense-idea-281222.ue.r.appspot.com/inbound/"
STATION_ID = 1

# Timing constants
CLICK_TIMEOUT = 1000  # milliseconds
LONG_PRESS_TIME = 10000  # milliseconds

# File names
CREDENTIALS_FILE = 'wifi_credentials.json'

# Sensor reads and uploads have separate schedules (milliseconds).
SAMPLE_INTERVAL_MS = 2000  # DHT22 must not be sampled faster than once per 2s.
UPLOAD_INTERVAL_MS = 5000
UPLOAD_RETRY_MS = 10000
MAX_UPLOAD_RETRY_MS = 60000
WIFI_RETRY_MS = 30000
HTTP_TIMEOUT = 5  # Socket operations; DNS/TLS timing also depends on firmware.
SETUP_CLIENT_TIMEOUT = 5
SETUP_REQUEST_TIMEOUT_MS = 10000
