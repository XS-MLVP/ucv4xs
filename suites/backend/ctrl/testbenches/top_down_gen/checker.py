from .model import events


def check_window(window, observed):
    expected = events(*window)
    assert observed == expected, f"window {window}: expected {expected}, got {observed}"
