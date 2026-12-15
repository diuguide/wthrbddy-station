# wthrbddy-station

Weather station for a Raspberry Pi Pico W, DHT22, Si7021 or HDC1080 sensor, and optional SSD1306
128 × 64 OLED. Firmware tested on MicroPython 1.24.1.

| Station | Sensor |
| --- | --- |
| 1 and 2 | DHT22 |
| 3 and 4 | Automatically identify Si7021 or HDC1080 |

Set the station number at deployment with `--station-id`; `config.py` selects the
sensor from that number. The repository default remains station 1 / DHT22.
Stations 3 and 4 both identify as HDC1080 on hardware (checked December 14, 2026),
using TI manufacturer/device IDs `0x5449`/`0x1050`. The firmware checks device identity instead of
assuming that every module at address `0x40` uses the Si7021 protocol.

The four connected boards were matched by their USB serial numbers:

| Station | USB serial number | Observed port | Sensor | Button GPIO |
| --- | --- | --- | --- | --- |
| 1 | `e661385283926935` | `/dev/ttyACM3` | DHT22 | GP17 |
| 2 | `e66164084381462b` | `/dev/ttyACM2` | DHT22 | GP17 |
| 3 | `e66164084381852b` | `/dev/ttyACM1` | HDC1080 | GP17 |
| 4 | `e6616408432a4a2a` | `/dev/ttyACM0` | HDC1080 | GP14 |

Ports can change after unplugging or restarting the computer. Prefer the stable
path `/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_<serial>-if00` for `--port`,
and always pass the matching `--station-id` when deploying to these boards.

## Set up Wi-Fi

1. **Click the button five times**, with less than one second between clicks.
   The screen counts your clicks and opens Wi-Fi setup.
2. On your iPhone, join **wthrbddy setup**. Password: **12345678**.
   Stay connected if the phone says **No Internet Connection**.
3. Open **http://192.168.4.1/** in Safari. Use the address on the station screen
   if it differs. The screen splits `http://` and the IP across two lines.
4. Enter your home Wi-Fi name and password, then tap **Connect station**.
   Leave the password blank for an open network. Follow the station screen while
   it connects. If connection fails, check the details and tap **Try again**.
5. Once settings are saved, the station closes the setup network and starts
   showing temperature and humidity. You can switch your phone back to normal Wi-Fi.

Five clicks also reopen setup during monitoring. Existing credentials are kept
until a new connection is successfully saved. To **erase Wi-Fi settings**, hold
the button for ten seconds. A countdown appears; release early to cancel.
The station restarts after clearing settings. Hold/reset works during retry
waits; an in-flight network operation can delay button detection.

## Normal operation

- The screen shows Fahrenheit temperature and humidity in large text.
- The configured sensor is sampled at most once every two seconds. The latest valid reading
  uploads every five seconds after a successful request.
- **WiFi offline:** local readings continue; connection retries happen every
  30 seconds. Five clicks let you change networks without waiting for recovery.
- **Upload retry:** readings continue. Failed uploads retry after 10, 20, 40,
  then 60 seconds until successful. Only HTTP 2xx responses count as success.
- **Sensor retry:** invalid/unavailable readings show placeholders; the sensor
  retries every two seconds. Stale readings are not uploaded as new measurements.
- Missing or failed OLED hardware does not stop sensor/network operation.

The phone page works without internet access. It includes Show/Hide password,
connection feedback and retry controls. Setup normally takes up to about
20 seconds after submission. The browser restores its controls after 35 seconds
without a response; check the station screen before retrying.

## Wiring

Disconnect power before changing wiring.

| Component | Pico W pin | Function |
| --- | --- | --- |
| OLED GND | Physical 3 | GND |
| OLED VCC | Physical 36 | 3.3V OUT |
| OLED SCL | Physical 2 / GP1 | I2C bus 0 SCL |
| OLED SDA | Physical 1 / GP0 | I2C bus 0 SDA |
| DHT22 data (stations 1–2) | Physical 20 / GP15 | Sensor input |
| Si7021/HDC1080 SDA (stations 3–4) | Physical 31 / GP26 | I2C bus 1 SDA |
| Si7021/HDC1080 SCL (stations 3–4) | Physical 32 / GP27 | I2C bus 1 SCL |
| Si7021/HDC1080 GND | Physical 33 | GND |
| Si7021/HDC1080 VCC/VIN | Physical 36 | 3.3V OUT |
| Button (stations 1–3) | Physical 22 to GND | Active low, internal pull-up |
| Button (station 4) | Physical 19 to physical 18 (GND) | Active low, internal pull-up |

For station 4, hold the board with the USB connector at the top and components
facing you. The button signal is the second pin from the bottom on the left
(physical 19); ground is immediately above it (physical 18). Station 4 uses this
alternate input to test the original button connection. GPIO numbers in Python
are different from physical pin numbers; `config.py` selects the input by station.

The OLED must use an SSD1306 controller at I2C address `0x3C`; SH1106 modules need
another driver. Keep the DHT22 data pull-up from the existing sensor circuit.
Both I2C sensor types use address `0x40` on a separate bus on the opposite side of the Pico.
Connect only the sensor for that station. Power the sensor breakout from 3.3V;
its SDA/SCL pull-ups must go to 3.3V. Most breakout boards include pull-ups; if
yours does not, add a 4.7 kΩ resistor from SDA to 3.3V and another from SCL to 3.3V.
The OLED and sensor can use the same 3.3V and ground breadboard rails.
Pin assignments, setup network details, upload endpoint and timing are in `config.py`.

### Remove the old status LED

The OLED now provides status feedback; the firmware no longer drives an external LED.
Disconnect USB and any other power source, then remove the LED circuit's jumper
from **GP16 (physical pin 21)**, its series resistor and LED, and its own ground
return wire. The exact ground pin used by that branch is not recorded here;
trace the wire from the LED. Keep shared ground rails and the ground connections
for the OLED, DHT22 and button. The button uses **physical pin 22** on stations
1–3 and **physical pin 19** on station 4.
See the [official Pico W pinout](https://datasheets.raspberrypi.com/picow/PicoW-A4-Pinout.pdf).

## Upload from VS Code / terminal

Close Thonny and other serial monitors first. This example targets station 3
by its stable USB path. Run from the project directory:

```sh
python3 -m venv .venv
.venv/bin/pip install mpremote
.venv/bin/python tools/deploy.py \
  --port /dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e66164084381852b-if00 \
  --station-id 3
```

Use `--station-id 1` or `2` for DHT22, and `3` or `4` for Si7021/HDC1080 detection. This generates
the device configuration in a temporary directory without editing the checkout.
If omitted, the station number in `config.py` is used (default: 1).

The deployment tool uploads **all eleven firmware files**, checks their SHA-256
hashes on the Pico, then restarts it to clear cached imports. Saved Wi-Fi settings
are preserved. On other systems, use your virtual environment's Python and the
Pico's serial port in place of the example USB path. For another board, change
both the port and station ID using the table above.

To upload and intentionally erase Wi-Fi settings:

```sh
.venv/bin/python tools/deploy.py \
  --port /dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e66164084381852b-if00 \
  --station-id 3 --clear-wifi
```

To watch the console:

```sh
.venv/bin/mpremote connect \
  /dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e66164084381852b-if00 repl
```

Thonny also works: stop the running program and upload `config.py`, `button.py`,
`conn.py`, `new_1.py`, `temp_1.py`, `weather_sensor.py`, `si7021.py`, `hdc1080.py`, `weather_display.py`,
`ssd1306.py`, then `main.py` to the Pico root. Set `STATION_ID` in the uploaded
`config.py` to the correct station number. Reset or power-cycle after copying **all** files. Keep the
existing `wifi_credentials.json` unless you intend to reconfigure the station.
`main.py` starts automatically at boot. To start manually after stopping it:
`import main; main.main()`.

An `unexpected keyword argument` error after an update usually means mixed files
or a cached old module. Upload the complete set and restart; credentials can stay.

## Pipeline and releases

GitHub Actions runs the host tests and packages firmware on pull requests to
`main`, pushes to `main`, and `v*` tags. The required merge check is **Station CI**.
The Actions run provides a `station-firmware` artifact for 30 days. No Pico or
Wi-Fi credentials are needed for CI; host tests use hardware fakes.

To publish a release after merging and checking the hardware:

```sh
git switch main
git pull --ff-only
git tag v1.0.0
git push origin v1.0.0
```

Use a new tag for every release. The pipeline tests the tagged revision, then
creates a GitHub Release with a ZIP and its SHA-256 checksum. The ZIP contains the
eleven firmware files, the USB deployment tool, licenses, instructions, a full
commit identifier and file checksums. It does not contain saved Wi-Fi settings.
This is a MicroPython source bundle; install MicroPython 1.24.1 separately.

Download and extract a release, then run from its extracted directory:

```sh
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/pip install mpremote
.venv/bin/python tools/deploy.py \
  --port /dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e66164084381852b-if00 \
  --station-id 3
```

To roll back, install an older release with the same command. Saved Wi-Fi
settings are preserved. CI does not flash hardware; complete the hardware
checks below before tagging. Local packaging uses:
`python3 tools/package_firmware.py --revision "$(git rev-parse HEAD)"`.

## Verification

```sh
python3 -m unittest discover -s tests -v
```

Host tests cover storage failures, corrupt credentials, button bounce/hold/counts,
clock wrap, connection cancellation/recovery, independent sensor/upload timing,
HTTP errors and backoff, malformed/fragmented/slow setup requests, cleanup errors,
OLED failure isolation, station-specific deployment, Si7021 protocol/CRC,
HDC1080 protocol, device detection, conversions and sensor recovery. Regression
tests also check station 4's alternate button GPIO, fresh samples after slow
Wi-Fi recovery, button activity immediately before upload, and avoiding OLED
redraws for changes smaller than its displayed precision.
Tests use hardware fakes; also check the actual Pico:

1. Boot and confirm `OLED I2C scan: ['0x3c']` and live readings (or setup prompts).
2. In setup, submit an incorrect password, then a valid one. Confirm retry works,
   settings save, and a reboot reconnects without another setup.
3. Temporarily disable the home network. Confirm local readings continue and the
   station reconnects when the network returns.
4. Confirm five clicks reopen setup and a ten-second hold clears settings.
5. On stations 3–4, confirm the sensor bus sees `0x40`, the console identifies
   `Sensor: Si7021` or `Sensor: HDC1080`, and both sensor readings
   appear. With power disconnected, unplug the sensor; after reboot/setup the
   station should show `Sensor retry` without uploading stale readings. Power
   off, reconnect it, and reboot to confirm readings and uploads resume.

For a sensor-only check after stopping the running program:

```python
from weather_sensor import create_sensor
sensor = create_sensor()
sensor.measure()
print(sensor.temperature(), 'C', sensor.humidity(), '%RH')
```

To test only the display, stop the station and run:

```python
import weather_display
weather_display.initialize()
weather_display.update(72.4, 65.0)
```

No sensor measurements or uploads happen in that display test. Power off before
unplugging/reconnecting the OLED; reboot to re-enable it after a failure.

## Implementation notes

`main.py` coordinates setup and monitoring. `button.py` debounces GPIO and keeps
button handling shared across connection waits and normal operation. `conn.py`
validates settings, writes to a temporary file, then renames it over the previous
settings. `new_1.py` serves the phone UI and accepts bounded HTTP requests.
`temp_1.py` reuses one sensor object, schedules reads/uploads separately, closes
responses in `finally`, and avoids allocating response bodies for logging.
After a Wi-Fi reconnection it takes any overdue sensor reading before uploading,
and checks the latest button state before starting a blocking upload.
`weather_sensor.py` creates the configured sensor with a common API. Stations 3–4
first check the Si7021 model ID and serial-number CRCs, then check both HDC1080
identity registers. Unknown devices are rejected and retried. `si7021.py`
uses no-hold RH/temperature commands, waits 30/15 ms for conversions, validates
both CRC-8 checksums before publishing a sample, and clips humidity to 0–100%.
I2C initialization failures are retried inside the sampling loop, so button and
Wi-Fi handling continue. A sensor read failure clears the displayed sample and
prevents uploads until a new complete reading succeeds.
`hdc1080.py` disables the heater, triggers paired 14-bit temperature/RH conversions,
waits 20 ms, and validates result length and reserved bits. HDC1080 provides no
measurement CRC. Configuration is reapplied per sample to recover after sensor
power loss; failed reads invalidate the sample just as with the other sensors.

Setup limits headers to 4 KB, bodies to 1 KB, idle socket operations to five
seconds, and the whole request read to ten seconds. Background browser connections
cannot overwrite the OLED instructions with an error prompt. Successful setup
allows a short response-delivery window before closing the AP.

Upload sockets use a five-second timeout. DNS resolution, TLS setup and vendor
firmware can still delay the synchronous loop; this is not a hard real-time
system. No threads or interrupt handlers perform network, flash or display work.
OLED updates compare readings at the displayed one-decimal precision and skip
unchanged readings/status; display errors disable further I2C
access until restart. The 50 ms I2C timeout bounds individual failed transfers.

Timing follows the [MicroPython DHT guidance](https://docs.micropython.org/en/v1.24.0/esp8266/tutorial/dht.html).
Si7021 commands, conversion timings, CRC and formulas follow the
[Silicon Labs Si7021-A20 datasheet](https://cdn.sparkfun.com/assets/b/1/b/8/5/Si7021-A20.pdf), sections 2 and 5.
HDC1080 identity, measurements and formulas follow the
[TI HDC1080 datasheet](https://www.ti.com/lit/ds/symlink/hdc1080.pdf), sections 8.5–8.6.
Connection success uses the [WLAN API's actual link/IP state](https://docs.micropython.org/en/v1.24.0/library/network.WLAN.html).
The vendored [SSD1306 driver](https://github.com/micropython/micropython-lib/tree/master/micropython/drivers/display/ssd1306)
retains its MIT attribution in `SSD1306_LICENSE.txt`.
