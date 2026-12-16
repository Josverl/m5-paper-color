# SPDX-License-Identifier: MIT

"""Explicit device check: call run(ssid, password, challenge) with runtime inputs."""

import hashlib
import socket
import time

import network
import papercolor
from papercolor_display import Display
from rx8130 import RX8130
from sht4x import SHT4X


def run(ssid, password, challenge):
    """Use only the approved AP; never scan, save or print credentials."""
    wlan = network.WLAN(network.STA_IF)
    if wlan.active():
        raise OSError(16, "Wi-Fi already active; refusing to replace another owner")
    display = None
    try:
        wlan.active(True)
        wlan.connect(ssid, password)
        started = time.ticks_ms()
        while not wlan.isconnected():
            if wlan.status() < 0:
                raise OSError("Wi-Fi connection failed")
            if time.ticks_diff(time.ticks_ms(), started) >= 20000:
                raise OSError(116, "Wi-Fi connection deadline expired")
            time.sleep_ms(100)
        assert wlan.ifconfig()[0] != "0.0.0.0"
        assert socket.getaddrinfo("example.com", 80, 0, socket.SOCK_STREAM)
        print("approved Wi-Fi DHCP and DNS exchange passed")

        bus = papercolor.i2c()
        temperature, humidity = SHT4X(bus).measure()
        assert -45 <= temperature <= 130 and 0 <= humidity <= 100
        when = RX8130(bus).datetime()
        assert 0 <= when[4] < 24 and 0 <= when[5] < 60
        display = Display()
        display.upload(b"\x11" * 120000, 1)
        assert not display.busy()
        assert wlan.isconnected()
        print("ROMFS sensor/RTC and native display SPI work while Wi-Fi connected")
        print("USB_CHALLENGE_SHA256", hashlib.sha256(challenge).digest().hex())  # noqa: FURB181 - No MicroPython hexdigest().
    finally:
        try:
            if display is not None:
                display.close()
        finally:
            try:
                wlan.disconnect()
            finally:
                wlan.active(False)
    assert not wlan.active() and not wlan.isconnected()
    print("Wi-Fi and USB checks passed; radio disabled")
