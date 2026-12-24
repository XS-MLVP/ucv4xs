"""Input drivers: the enqueue channels and the static control channels.

Only these owners write DUT inputs.  The enqueue channels use Toffee's
``SyncSingleCycleDriver`` (acceptance is the next rising edge; there is no
ready), while response/wakeup/flush/busy/load-cancel inputs are held by
``StaticInputBank``.  Both refuse to drive an output pin through
``drive_data``, so direction mistakes fail on the real signal.
"""

from __future__ import annotations

from toffee import Bundle, Field
from toffee.data import drive_data
from toffee.sync_drivers import SyncSingleCycleDriver

from .bundle import ENQ_BIT_SUFFIXES, port_width
from .transactions import EnqRequest

__all__ = ["EnqDriver", "StaticInputBank"]


def _enq_bundle(dut, channel: int) -> Bundle:
    schema = {"valid": Field(getattr(dut, f"in_enq_{channel}_valid"), 1)}
    for suffix in ENQ_BIT_SUFFIXES:
        name = f"in_enq_{channel}_bits_{suffix}"
        schema[suffix] = Field(getattr(dut, name), port_width(name))
    return Bundle.bind(dut, schema, path=f"enq{channel}")


class EnqDriver(SyncSingleCycleDriver[EnqRequest]):
    """Drive one enqueue channel; every send is one accepted-or-masked edge."""

    def __init__(self, env, channel: int) -> None:
        self.env = env
        self.channel = channel
        self.bundle = _enq_bundle(env.dut, channel)
        self._idle = {"valid": 0, **{suffix: 0 for suffix in ENQ_BIT_SUFFIXES}}
        super().__init__(env.clock, self.bundle, idle=self._idle,
                         name=f"enq{channel}", encoder=lambda request: request.as_bits())

    def initialize_idle(self) -> None:
        drive_data(self.bundle, self._idle, f"enq{self.channel}.idle")


class StaticInputBank:
    """Exclusive owner of all non-enqueue control inputs, held at known values."""

    def __init__(self, env) -> None:
        self.env = env
        self.groups = {
            owner: env.ownership.inputs[owner]
            for owner in env.ownership.input_groups
            if owner not in {"enq_0", "enq_1", "clock_reset"}
        }
        self.values: dict[str, dict[str, int]] = {
            owner: {name: 0 for name in env.ownership.input_groups[owner]}
            for owner in self.groups
        }

    def clear(self) -> None:
        for owner, values in self.values.items():
            for name in values:
                values[name] = 0
        self.apply()

    def apply(self) -> None:
        for owner, bundle in self.groups.items():
            bundle.drive(self.values[owner])

    def set_names(self, mapping: dict[str, int]) -> None:
        for name, value in mapping.items():
            owner = self.env.ownership.claims.get(name)
            if owner not in self.values:
                raise KeyError(f"{name!r} is not a static input owned by this bank")
            self.values[owner][name] = int(value)
        self.apply()

    def clear_names(self, names) -> None:
        for name in names:
            owner = self.env.ownership.claims.get(name)
            if owner not in self.values:
                raise KeyError(f"{name!r} is not a static input owned by this bank")
            self.values[owner][name] = 0
        self.apply()

    def set_flush(self, *, valid: int = 0, level: int = 0, rob_flag: int = 0,
                  rob_value: int = 0, rob_is_former: int = 0) -> None:
        self.set_names({
            "in_flush_valid": valid,
            "in_flush_bits_level": level,
            "in_flush_bits_robIdx_flag": rob_flag,
            "in_flush_bits_robIdx_value": rob_value,
            "in_flush_bits_robIdx_isFormer": rob_is_former,
        })

    def clear_flush(self) -> None:
        self.clear_names(("in_flush_valid", "in_flush_bits_level",
                          "in_flush_bits_robIdx_flag", "in_flush_bits_robIdx_value",
                          "in_flush_bits_robIdx_isFormer"))

    def set_wakeup(self, group: str, index: int, *, wen: int = 1, pdest: int = 0,
                   is_load: int = 0, load_dependency=(0, 0, 0)) -> None:
        if group not in {"fpWbM4Vec", "fpWbM2Vec", "fpWbM2D1Vec"}:
            raise ValueError(f"unknown wakeup group {group!r}")
        mapping = {
            f"in_wakeup_{group}_{index}_wen": wen,
            f"in_wakeup_{group}_{index}_pdest": pdest,
        }
        if group == "fpWbM4Vec":
            mapping[f"in_wakeup_{group}_{index}_isLoad"] = is_load
        else:
            for dep, value in enumerate(load_dependency):
                mapping[f"in_wakeup_{group}_{index}_loadDependency_{dep}"] = value
        self.set_names(mapping)

    def clear_wakeup(self, group: str, index: int) -> None:
        names = [f"in_wakeup_{group}_{index}_wen", f"in_wakeup_{group}_{index}_pdest"]
        if group == "fpWbM4Vec":
            names.append(f"in_wakeup_{group}_{index}_isLoad")
        else:
            names.extend(f"in_wakeup_{group}_{index}_loadDependency_{d}" for d in range(3))
        self.clear_names(names)

    def set_response(self, channel: str, *, fail: int = 0, success: int = 0,
                     src_cancel=(0, 0, 0)) -> None:
        if channel not in {"is0", "is1", "ex0", "ex1"}:
            raise ValueError(f"unknown response channel {channel!r}")
        mapping = {f"in_resps_{channel}_0_fail": fail,
                   f"in_resps_{channel}_0_success": success}
        for index, value in enumerate(src_cancel):
            mapping[f"in_resps_{channel}_0_srcCancel_{index}"] = value
        self.set_names(mapping)

    def clear_response(self, channel: str) -> None:
        names = [f"in_resps_{channel}_0_fail", f"in_resps_{channel}_0_success"]
        names.extend(f"in_resps_{channel}_0_srcCancel_{i}" for i in range(3))
        self.clear_names(names)

    def set_busy_read(self, *, read_bits: int = 0, normal_block: int = 0,
                      non_fixed_block: int = 0) -> None:
        self.set_names({
            "in_fromWbFuBusyTable_fpWbFuBusyTableRead_0": read_bits,
            "in_fromWbFuBusyTable_fpCtrlBlockRead_0_normalFuBlock": normal_block,
            "in_fromWbFuBusyTable_fpCtrlBlockRead_0_nonFixedLatFuBlock": non_fixed_block,
        })
