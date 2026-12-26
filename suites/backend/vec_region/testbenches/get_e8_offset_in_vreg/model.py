from .transactions import Element


def byte_offset(element: Element) -> int:
    return (element.index * element.size_bytes) % 16
