import machine
import utime
import network
import json
from conn import connect_to_wifi
from config import BUTTON_PIN, LED_PIN, CLICK_TIMEOUT, CREDENTIALS_FILE

# The display is optional, including when its files have not been uploaded.
try:
    import weather_display as oled
    oled.initialize()
except Exception as e:
    oled = None
    print("OLED unavailable:", e)

def show(*lines):
    if oled is not None:
        oled.message(*lines)


def start_weather():
    show("WiFi connected", "Reading sensor")
    import temp_1


def setup_prompt(*lines):
    show(*(lines + ("WiFi setup:", "Click button 5x", "quickly to begin")))


show("Starting station", "Loading settings")

# Define GPIO pins for button and LED
button_pin = machine.Pin(BUTTON_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
led_pin = machine.Pin(LED_PIN, machine.Pin.OUT)

# Initialize variables
click_count = 0
last_click_time = utime.ticks_ms()

# Ensure AP is disabled
ap = network.WLAN(network.AP_IF)
ap.active(False)

def load_wifi_credentials():
    """
    Load WiFi credentials from a file.
    
    :return: Tuple of (ssid, password) if credentials exist, otherwise (None, None)
    """
    try:
        with open(CREDENTIALS_FILE, 'r') as f:
            credentials = json.load(f)
            return credentials['ssid'], credentials['password']
    except Exception as e:
        print(f"Failed to load WiFi credentials: {e}")
        return None, None

# Load WiFi credentials and attempt to connect
ssid, password = load_wifi_credentials()
if ssid:
    if connect_to_wifi(ssid, password, progress=show):
        print("WiFi connected successfully. Running temp_1.py...")
        start_weather()
        while True:
            pass  # Infinite loop to stop further execution
    setup_prompt("Saved WiFi failed")
else:
    setup_prompt("No saved WiFi")

print('Listening for button....')
# Main loop to listen for button press
while True:
    if click_count and utime.ticks_diff(utime.ticks_ms(), last_click_time) > CLICK_TIMEOUT:
        click_count = 0
        setup_prompt("Clicks timed out")
    
    if button_pin.value() == 0:
        # Button pressed (pull-up resistor configuration)
        led_pin.on()  # Turn on the LED
        utime.sleep(0.1)  # Wait for debounce time or perform other actions
        while button_pin.value() == 0:
            pass  # Wait for button release
        led_pin.off()  # Turn off the LED once the button is released
        
        click_count += 1
        current_time = utime.ticks_ms()
        if utime.ticks_diff(current_time, last_click_time) > CLICK_TIMEOUT:
            # If more than 1 second has elapsed since last click, reset count
            click_count = 1
        last_click_time = current_time
        
        print("Button clicked. Count:", click_count)
        show("WiFi setup", "Button: %d/5" % click_count, "Keep clicking", "quickly")
        
        if click_count == 5:
            print("Button clicked 5 times! Creating Access Point...")
            show("5 clicks received", "Starting setup")
            import new_1
            if new_1.run_setup(progress=show):
                start_weather()
            click_count = 0
            
    utime.sleep(0.1)  # Small delay to debounce and reduce CPU usage
