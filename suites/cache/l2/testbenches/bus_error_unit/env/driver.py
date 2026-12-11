"""Exclusive writer of a complete leaf frame at a stable clock boundary."""

from .bundle import REPORT_SOURCES


class FrameDriver:
    def __init__(self, bundle):
        self._bundle = bundle
        self._pins = bundle.claim(self)

    def drive(self, frame):
        opcode, size, source, address, mask, data = frame.payload
        levels = {"reset": int(frame.reset), "d.ready": int(frame.ready),
                  "a.valid": int(frame.request is not None), "a.opcode": opcode, "a.size": size,
                  "a.source": source, "a.address": address, "a.mask": mask, "a.data": data}
        for name, (valid, bits) in zip(REPORT_SOURCES, frame.reports, strict=True):
            levels[f"{name}.valid"] = valid
            levels[f"{name}.bits"] = bits
        for field, pin in self._pins.items():
            pin.ImmSet(levels[field])

    def close(self):
        self._bundle.release(self)
