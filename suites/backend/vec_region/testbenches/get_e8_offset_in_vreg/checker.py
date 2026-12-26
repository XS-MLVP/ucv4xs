from .model import byte_offset
from .transactions import Element


def check_offset(element: Element, actual: int):
    expected = byte_offset(element)
    assert actual == expected, f"{element}: expected byte offset {expected}, got {actual}"
