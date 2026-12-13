"""Debounced button input shared by setup, WiFi waits and monitoring."""

import machine
import utime
from config import BUTTON_PIN, LED_PIN, CLICK_TIMEOUT, LONG_PRESS_TIME


class Button:
    def __init__(self, on_click=None, on_hold=None, on_reset=None):
        self.pin = machine.Pin(BUTTON_PIN, machine.Pin.IN, machine.Pin.PULL_UP)
        self.led = machine.Pin(LED_PIN, machine.Pin.OUT)
        self.led.off()
        self.on_click = on_click
        self.on_hold = on_hold
        self.on_reset = on_reset
        self.raw = 1
        self.stable = 1
        self.changed_at = utime.ticks_ms()
        self.pressed_at = None
        self.last_click = None
        self.click_count = 0
        self.hold_seconds = 0
        self.setup_requested = False
        self.reset_fired = False

    @property
    def pressed(self):
        return self.stable == 0

    def poll(self):
        now = utime.ticks_ms()
        value = self.pin.value()
        if value != self.raw:
            self.raw = value
            self.changed_at = now
        if value != self.stable and utime.ticks_diff(now, self.changed_at) >= 30:
            self.stable = value
            if self.pressed:
                self.pressed_at = now
                self.led.on()
            else:
                self.led.off()
                if self.hold_seconds < 2:
                    if self.last_click is None or utime.ticks_diff(now, self.last_click) > CLICK_TIMEOUT:
                        self.click_count = 0
                    self.click_count += 1
                    self.last_click = now
                    if self.on_click:
                        self.on_click(self.click_count)
                    if self.click_count >= 5:
                        self.setup_requested = True
                        self.click_count = 0
                self.pressed_at = None
                self.hold_seconds = 0
                self.reset_fired = False
        if self.pressed:
            held = utime.ticks_diff(now, self.pressed_at)
            seconds = held // 1000
            if seconds >= 2 and seconds != self.hold_seconds:
                self.hold_seconds = seconds
                self.click_count = 0
                if self.on_hold:
                    self.on_hold(seconds)
            if held >= LONG_PRESS_TIME and self.on_reset and not self.reset_fired:
                self.reset_fired = True
                self.on_reset()
        elif self.click_count and utime.ticks_diff(now, self.last_click) > CLICK_TIMEOUT:
            self.click_count = 0
            if self.on_click:
                self.on_click(0)
        return self.setup_requested
