"""Single owner of Directory request, write, and reset inputs."""

from dataclasses import asdict

from .bundle import INPUTS, MSHR0_PORTS, REPLACER_PORTS
from suites.cache.l2.testbenches.directory.transactions import ColdRefill, MetaWrite, Mshr0Status, TagWrite, write_intents


class DirectoryDriver:
    # One edge carries coordinated read and write intents. The ordinary
    # ReadyValid driver alone cannot express this plus a valid-low control.
    def __init__(self, ports):
        self.ports = ports
        self.ports.claim_inputs(self, INPUTS)

    def enable_multislot(self):
        self.ports.bind_multislot_inputs(self)

    def drive(self, *, read=None, write=None, valid=True, reset=False, mshr=None, context=None):
        values = dict.fromkeys(INPUTS, 0)
        values["reset"] = int(reset)
        if read is not None:
            values.update(
                read_valid=int(valid), read_set=read.set_index, read_tag=read.tag,
                read_way_mask=0xff,
            )
            values.update(zip(REPLACER_PORTS, read.replacer_info, strict=True))
        if isinstance(read, ColdRefill):
            values.update(refill=1, mshr_id=read.mshr_id)
        active = (() if mshr is None else ((0, mshr),)) if context is None else context
        for slot, status in active:
            if not isinstance(status, Mshr0Status):
                raise TypeError("MSHR drive requires a complete producer snapshot")
            values[f"ms{slot}_valid"] = 1
            values.update({f"ms{slot}_{field}": getattr(status, field) for field in MSHR0_PORTS})
            values.update({f"ms{slot}_meta_{field}": value for field, value in asdict(status.meta).items()})
        for intent in write_intents(write):
            self._drive_write(values, intent)
        self.ports.drive(self, values)
        return values

    @staticmethod
    def _drive_write(values, write):
        if isinstance(write, TagWrite):
            values.update(
                tag_valid=1, tag_set=write.set_index, tag_mask=1 << write.way,
                tag_data=write.tag,
            )
        elif isinstance(write, MetaWrite):
            values.update(meta_valid=1, meta_set=write.set_index, meta_mask=1 << write.way)
            values.update({f"meta_{key}": value for key, value in asdict(write.meta).items()})
