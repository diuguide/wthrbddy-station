# wthrbddy-station

MicroPython weather station for Raspberry Pi Pico W with a DHT22 and optional
SSD1306 128 x 64 I2C OLED.

## OLED wiring

Disconnect power before changing wiring.

| OLED | Pico W physical pin | GPIO/function |
| --- | --- | --- |
| GND | 3 | GND |
| VCC | 36 | 3.3V OUT |
| SCL | 2 | GP1, I2C bus 0 |
| SDA | 1 | GP0, I2C bus 0 |

The expected address is `0x3C`. The driver assumes an SSD1306 controller;
an SH1106 display needs a different driver even if its address matches.

## Behavior and files

`main.py` initializes the optional display before connecting to WiFi. Initialization
scans I2C bus 0 at 400 kHz and logs the detected addresses. The screen initially
shows the centered `wthrbddy` title, then startup and WiFi setup progress.

### WiFi setup on the screen

1. With no saved credentials (or after saved WiFi fails), the screen asks for
   five quick button clicks. Each released click shows `Button: 1/5` through
   `Button: 5/5`. Leave less than one second between clicks; a longer gap resets
   the count and displays the setup prompt again.
2. After the fifth click, the screen shows AP creation and web server startup.
   Once the server is listening, it tells you to join **wthrbddy setup** on your
   phone using **12345678**. These values come from `config.py`.
3. The screen says **Open Safari:** and shows **http://** with **192.168.4.1/**
   on the next line to fit the display. Open **http://192.168.4.1/** in Safari,
   or use the AP IP shown on the screen if it differs. Stay on that WiFi network
   even if your phone says
   it has no internet. There is no automatic captive-portal redirect.
4. When the setup page is served, the screen asks you to enter your home WiFi
   SSID and password and tap **Connect**. The Safari address remains visible
   until credentials are submitted. An open home network can use a blank password.
5. The screen reports details received, connection polling, waiting for an IP
   when the radio reports that state, the connected IP, and saving settings.
   Success requires `WLAN.isconnected()`; it is never inferred from elapsed time.
   Connection attempts wait up to about 20 seconds with the default settings.
6. Incorrect credentials, an unavailable network, connection errors or timeout
   produce a failure prompt. The setup AP and form stay available for retry.
   Some Pico firmware keeps reporting “connecting” for authentication failures;
   in that case the screen reports a timeout rather than guessing the cause.
7. After connection and saving succeed, the AP closes and weather monitoring
   starts immediately. Future boots connect using the saved credentials and
   display connection progress before readings. Hold the button for ten seconds
   during normal monitoring to clear saved credentials and restart for setup.

Prompts follow actual server, request, radio and file-save events. The browser
shows success only after credentials have been tested and saved. See the
[MicroPython WLAN API](https://docs.micropython.org/en/v1.27.0/library/network.WLAN.html)
for connection status and IP semantics.

The phone page uses a responsive green-and-cream layout, large labeled inputs,
a Show/Hide password control and clear connecting, error and success states.
It prevents duplicate submissions while connecting and allows retries after
failures. All styles, icons and scripts are served by the Pico, with no external
fonts or internet dependencies. Responses disable caching so refreshing the page
loads the current setup UI.

`temp_1.py` continues to take one DHT22 measurement per cycle and send the same
Fahrenheit/humidity URL. It displays that existing sample before the HTTP request,
so slow or failed uploads do not delay the first reading. Sensor failures display
`Sensor error` and the existing ten-second retry delay. No additional sensor
measurements or network connections are made by the display code.

During normal monitoring the screen shows three centered lines: `wthrbddy`, Fahrenheit temperature
(for example, `72.4°F`) and humidity (for example, `65.0%`). The title uses the
driver's built-in 8 x 8 font. The two readings use a compact bitmap font scaled
to 21 pixels tall, with one decimal place and explicit `°F` and `%` symbols.
Both readings fit the 128 x 64 screen across the DHT22's measurement range,
including negative temperatures and 100% humidity. Setup prompts use the built-in
8 x 8 font, with long lines wrapped to fit. No extra font files or modules are needed.

Normal monitoring keeps the existing button/LED behavior, polling intervals and
error retry sleep. No display threads or display retry loops are added.
I2C transfers are synchronous: a full screen refresh takes approximately 25 ms
on the wire at 400 kHz, plus drawing overhead, before transmitting the sample. Bus
transactions have a 50 ms timeout; a stuck bus can also take time during the
one-time address scan. This is not a hard real-time loop.

Missing files, a missing address, initialization errors and refresh errors are
caught. After a display failure, OLED access is disabled until restart, with no
repeated bus retries and no display-triggered ten-second station error sleep.
Sensor monitoring and transmission continue. Reconnect a failed OLED with power
off and reboot to initialize it again.

Modified files:

- `main.py`: startup, click-count prompts and transition into setup or weather.
- `conn.py`: bounded WiFi connection polling and actual-state progress reports.
- `new_1.py`: setup AP, phone form, request handling and credential-save progress.
- `temp_1.py`: optional initialization, live readings before upload and sensor errors.
- `README.md`: wiring, deployment and testing instructions.

New files:

- `weather_display.py`: scan, initialization, layout and failure isolation.
- `ssd1306.py`: vendored MicroPython SSD1306 driver.
- `SSD1306_LICENSE.txt`: upstream MIT license and attribution for the driver.
- `tests/test_weather_display.py`: host-side tests using hardware/network fakes.
- `tests/test_wifi_setup.py`: boot, connection and phone setup tests.

The driver is from [MicroPython's micropython-lib SSD1306 module](https://github.com/micropython/micropython-lib/tree/master/micropython/drivers/display/ssd1306).
The bus configuration follows the [MicroPython I2C API](https://docs.micropython.org/en/latest/library/machine.I2C.html).

## Transfer with Thonny

1. Connect the Pico W by USB. In Thonny, select **MicroPython (Raspberry Pi Pico)**
   as the interpreter and choose its USB serial port. Use the existing working
   MicroPython firmware; reflashing is not required for this change.
2. Click **Stop/Restart backend** (or press Ctrl+C in the Shell) to interrupt
   the running station before copying files. Open **View > Files** if needed.
3. Open each local file, choose **File > Save as > Raspberry Pi Pico**, and save
   to the device's root directory using the exact filename. Transfer
   `ssd1306.py`, `weather_display.py`, `conn.py`, `new_1.py`, `temp_1.py`,
   then `main.py`. Alternatively,
   use the Files pane's **Upload to /** action for the selected local files.
4. Keep the existing `config.py` and `wifi_credentials.json` on the board. A
   fresh board also needs `config.py`; WiFi credentials are created by setup.
   Keep `SSD1306_LICENSE.txt` with the driver distribution (it can also be
   copied to the board). The README and host tests do not need to be uploaded.
5. Reset or power-cycle the Pico W to run `main.py`. In the Shell, look for
   `OLED I2C scan: ['0x3c']` (possibly with other detected addresses). The OLED
   should show startup/connection progress, followed by current temperature and
   humidity as soon as the first sensor sample is available. On an unconfigured
   board, follow the five-click and phone prompts above. Confirm normal upload
   responses and button/LED behavior still work. Try incorrect WiFi credentials
   first to verify retry prompts, then valid credentials and a reboot to verify
   that the settings were saved.

### VS Code and USB access

Thonny is optional. VS Code can edit the project, and MicroPython's
[mpremote tool](https://docs.micropython.org/en/latest/reference/mpremote.html)
can transfer files and access the USB console from its terminal. Close Thonny
and any other serial monitor before connecting; this Pico appears as
`/dev/ttyACM0` on Linux.

With `mpremote` installed, upload the application files together:

```sh
mpremote connect /dev/ttyACM0 fs cp weather_display.py conn.py new_1.py temp_1.py main.py :/
```

Keep the existing `config.py`, `ssd1306.py` and `wifi_credentials.json` on the
board. After uploading, reset or power-cycle the Pico to clear cached imports
and start `main.py`. Open the console with
`mpremote connect /dev/ttyACM0 repl` to watch startup output.

If startup raises `TypeError: unexpected keyword argument 'progress'`, the
running `conn` module is older than the new `main.py`. Upload all five files
above and reboot even if `conn.py` on the board already contains `progress`:
interrupting a program does not clear imported modules from memory. Saved WiFi
credentials do not need to be deleted. `main.py` runs automatically on reboot;
the manual Python import is `import main`, without `.py`.

## Test the display independently

The test commands below use no DHT sensor and send no weather data. Stop the
running station in Thonny with Ctrl+C before using the Shell.

First, check just the wiring and address in the Shell:

```python
from machine import I2C, Pin
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=400000, timeout=50000)
print([hex(address) for address in i2c.scan()])
```

Expect `0x3c` in the list. If the scan is empty or raises an exception, power off
and check the four connections, supply voltage and the module's I2C pull-ups.
If only `0x3d` appears, check the module's address jumper/configuration; the
station is intentionally configured for `0x3C`.

Then test the driver directly:

```python
from ssd1306 import SSD1306_I2C
screen = SSD1306_I2C(128, 64, i2c, addr=0x3C)
screen.fill(0)
screen.text("OLED OK", 0, 0)
screen.rect(0, 16, 128, 48, 1)
screen.show()
```

Expect `OLED OK` and a rectangle reaching the bottom and side edges. Finally,
check the station layout without starting its sensor/upload loop:

```python
import sys
sys.modules.pop("weather_display", None)  # Clear any previously initialized helper.
import weather_display
print("OLED ready:", weather_display.initialize())
```

Expect `True`, the centered `wthrbddy` title and large `--.-°F` and `--.-%`
placeholders. This test does not connect WiFi or fabricate sensor values.
To preview sample readings, run `weather_display.update(72.4, 65.0)`.
If initialization returns `False`, inspect the Shell diagnostic, correct
the issue and repeat the helper test (including clearing its cached module).
Power off before changing wiring. Reset the board afterwards to resume normal
station operation.

To check failure isolation, power off, disconnect the OLED, and power on again.
Confirm a missing-display diagnostic, continuing sensor logs and normal upload
responses. Reconnect with power off and reboot to restore the display. Host tests
also simulate a display failing during operation and verify subsequent uploads.

## Host-side verification

From this project directory, run:

```sh
python3 -m unittest discover -s tests -v
```

The tests cover wiring/scan configuration, centered title and large readings,
screen bounds, Fahrenheit/percent glyphs, absent files/devices, scan/initialization/update errors,
HTTP failure, continued uploads after OLED failure, one sensor measurement per
cycle, sensor failure prompts, unchanged monitoring polling/retry sleeps and the
vendored driver's I2C buffer. Setup tests cover five-click counting and timeout,
saved WiFi success/failure, radio errors, final-poll success, AP startup timeout,
packed/fragmented HTTP requests, credential validation, failed-connect/save
retries, and a phone disconnecting after successful setup.
They use fakes and do not establish electrical compatibility or measure real
hardware timing; use the Thonny checks above on the board.
