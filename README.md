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
shows placeholders for readings, plus the actual station WiFi connection status.
Once connected, the status is refreshed before temperature monitoring starts.

`temp_1.py` continues to take one DHT22 measurement per cycle and send the same
Fahrenheit/humidity URL. After each HTTP attempt, it passes that existing sample
to the display, including when HTTP fails. Celsius is calculated from the existing
Fahrenheit value. No additional sensor measurements or network connections are
made by the display code. WiFi shows `Connected` or `Offline`, refreshed with each
sample; this describes the station's upstream connection, not AP setup clients.

The screen uses six rows: title, divider, Fahrenheit, Celsius, humidity and WiFi.
All text fits the 128 x 64 display using the driver's built-in 8 x 8 font.

There are no added sleeps, timers, threads or display retry loops. The existing
sensor setup, HTTP request, button/LED behavior, polling intervals and error retry
sleep are preserved. I2C transfers are synchronous: a full screen refresh takes
approximately 25 ms on the wire at 400 kHz, plus drawing overhead. It runs after
the HTTP attempt so it does not postpone transmission of that sample. Bus
transactions have a 50 ms timeout; a stuck bus can also take time during the
one-time address scan. This is not a hard real-time loop.

Missing files, a missing address, initialization errors and refresh errors are
caught. After a display failure, OLED access is disabled until restart, with no
repeated bus retries and no display-triggered ten-second station error sleep.
Sensor monitoring and transmission continue. Reconnect a failed OLED with power
off and reboot to initialize it again.

Modified files:

- `main.py`: optional startup initialization and connected-status refresh.
- `temp_1.py`: optional initialization for direct execution and refresh after HTTP.
- `README.md`: wiring, deployment and testing instructions.

New files:

- `weather_display.py`: scan, initialization, layout and failure isolation.
- `ssd1306.py`: vendored MicroPython SSD1306 driver.
- `SSD1306_LICENSE.txt`: upstream MIT license and attribution for the driver.
- `tests/test_weather_display.py`: host-side tests using hardware/network fakes.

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
   `ssd1306.py`, `weather_display.py`, `temp_1.py`, then `main.py`. Alternatively,
   use the Files pane's **Upload to /** action for the selected local files.
4. Keep the existing `config.py`, `conn.py`, `new_1.py` and
   `wifi_credentials.json` on the board. A fresh board also needs those three
   Python files; WiFi credentials are created by the existing setup process.
   Keep `SSD1306_LICENSE.txt` with the driver distribution (it can also be
   copied to the board). The README and host tests do not need to be uploaded.
5. Reset or power-cycle the Pico W to run `main.py`. In the Shell, look for
   `OLED I2C scan: ['0x3c']` (possibly with other detected addresses). The OLED
   should show current temperature and humidity once the first HTTP attempt
   finishes. Confirm the normal temperature logs, upload responses and button/LED
   behavior still work.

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

Expect `True`, the `WEATHER STATION` title, blank reading placeholders and the
actual current WiFi status. This test does not connect WiFi or fabricate sensor
values. If initialization returns `False`, inspect the Shell diagnostic, correct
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

The tests cover wiring/scan configuration, screen bounds, Fahrenheit/Celsius
conversion, WiFi status, absent files/devices, scan/initialization/update errors,
HTTP failure, continued uploads after OLED failure, one sensor measurement per
cycle, unchanged polling/retry sleeps and the vendored driver's I2C buffer.
They use fakes and do not establish electrical compatibility or measure real
hardware timing; use the Thonny checks above on the board.
