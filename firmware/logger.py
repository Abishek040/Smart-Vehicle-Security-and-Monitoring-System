"""Lightweight serial logger for MicroPython on Raspberry Pi Pico 2 W."""

import time


def _stamp():
    try:
        ms = time.ticks_ms()
        return "{:08d}ms".format(ms)
    except AttributeError:
        return "{:.2f}s".format(time.time())


def log(level, module, message):
    print("[{}] [{}] [{}] {}".format(_stamp(), level, module, message))


def info(module, message):
    log("INFO", module, message)


def warn(module, message):
    log("WARN", module, message)


def error(module, message):
    log("ERROR", module, message)
