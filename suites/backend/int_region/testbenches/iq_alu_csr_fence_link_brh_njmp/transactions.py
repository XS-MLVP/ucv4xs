"""Transaction records and public API results for IssueQueueAluCsrFenceLinkBrhNjmp."""

from dataclasses import dataclass, field
from typing import Any, Mapping


LEGAL_FU_TYPES = frozenset({1 << 0, 1 << 1, 1 << 2, 1 << 5, 1 << 6, 1 << 9})


def _require_range(name, value, low, high):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if value < low or value > high:
        raise ValueError(f"{name}={value} outside [{low}, {high}]")


@dataclass(frozen=True)
class EnqTransaction:
    """One legal enqueue transaction carried by an enq lane."""

    uid: int
    fu_type: int
    rob_value: int
    ftq_value: int = 0
    ftq_offset: int = 0
    fu_op_type: int = 0
    imm: int = 0
    sel_imm: int = 0
    pdest: int = 0
    rf_wen: bool = False
    psrc_0: int = 0
    psrc_1: int = 0
    src_type_0: int = 0
    src_type_1: int = 0
    src_state_0: bool = True
    src_state_1: bool = True
    rob_flag: bool = False
    rob_is_former: bool = False
    ftq_flag: bool = False
    channel_idx: int = 0
    is_rvc: bool = False
    pred_taken: bool = False
    ras_action: int = 0
    src_load_dependency: tuple = field(
        default_factory=lambda: (0, 0, 0, 0, 0, 0)
    )
    use_reg_cache: tuple = field(default_factory=lambda: (False, False))
    reg_cache_idx: tuple = field(default_factory=lambda: (0, 0))

    def __post_init__(self):
        if self.fu_type not in LEGAL_FU_TYPES:
            raise ValueError(
                f"fu_type={self.fu_type:#x} is outside the supported one-hot classes"
            )
        _require_range("uid", self.uid, 0, (1 << 63) - 1)
        _require_range("rob_value", self.rob_value, 0, 0xFF)
        _require_range("ftq_value", self.ftq_value, 0, 0x3F)
        _require_range("ftq_offset", self.ftq_offset, 0, 0x1F)
        _require_range("fu_op_type", self.fu_op_type, 0, 0xFFF)
        _require_range("imm", self.imm, 0, 0xFFFFFFFF)
        _require_range("sel_imm", self.sel_imm, 0, 0xF)
        _require_range("pdest", self.pdest, 0, 0xFF)
        _require_range("psrc_0", self.psrc_0, 0, 0xFF)
        _require_range("psrc_1", self.psrc_1, 0, 0xFF)
        _require_range("src_type_0", self.src_type_0, 0, 0xF)
        _require_range("src_type_1", self.src_type_1, 0, 0xF)
        _require_range("channel_idx", self.channel_idx, 0, 0x7)
        _require_range("ras_action", self.ras_action, 0, 0x3)
        if len(self.src_load_dependency) != 6:
            raise ValueError("src_load_dependency must contain six 2-bit values")
        for index, value in enumerate(self.src_load_dependency):
            _require_range(f"src_load_dependency[{index}]", value, 0, 0x3)
        if len(self.use_reg_cache) != 2:
            raise ValueError("use_reg_cache must contain two booleans")
        if len(self.reg_cache_idx) != 2:
            raise ValueError("reg_cache_idx must contain two values")
        for index, value in enumerate(self.reg_cache_idx):
            _require_range(f"reg_cache_idx[{index}]", value, 0, 0x3F)

    def to_port_values(self, lane):
        """Encode this transaction into real enq port names."""
        if lane not in (0, 1):
            raise ValueError("lane must be 0 or 1")
        prefix = f"io_enq_{lane}_"
        deps = self.src_load_dependency
        return {
            f"{prefix}valid": 1,
            f"{prefix}bits_isRVC": int(self.is_rvc),
            f"{prefix}bits_predTaken": int(self.pred_taken),
            f"{prefix}bits_ftqPtr_flag": int(self.ftq_flag),
            f"{prefix}bits_ftqPtr_value": self.ftq_value,
            f"{prefix}bits_ftqOffset": self.ftq_offset,
            f"{prefix}bits_srcType_0": self.src_type_0,
            f"{prefix}bits_srcType_1": self.src_type_1,
            f"{prefix}bits_fuType": self.fu_type,
            f"{prefix}bits_fuOpType": self.fu_op_type,
            f"{prefix}bits_rfWen": int(self.rf_wen),
            f"{prefix}bits_selImm": self.sel_imm,
            f"{prefix}bits_imm": self.imm,
            f"{prefix}bits_robIdx_flag": int(self.rob_flag),
            f"{prefix}bits_robIdx_value": self.rob_value,
            f"{prefix}bits_robIdx_isFormer": int(self.rob_is_former),
            f"{prefix}bits_chanelIdx": self.channel_idx,
            f"{prefix}bits_psrc_0": self.psrc_0,
            f"{prefix}bits_psrc_1": self.psrc_1,
            f"{prefix}bits_pdest": self.pdest,
            f"{prefix}bits_rasAction": self.ras_action,
            f"{prefix}bits_srcState_0": int(self.src_state_0),
            f"{prefix}bits_srcState_1": int(self.src_state_1),
            f"{prefix}bits_srcLoadDependency_0_0": deps[0],
            f"{prefix}bits_srcLoadDependency_0_1": deps[1],
            f"{prefix}bits_srcLoadDependency_0_2": deps[2],
            f"{prefix}bits_srcLoadDependency_1_0": deps[3],
            f"{prefix}bits_srcLoadDependency_1_1": deps[4],
            f"{prefix}bits_srcLoadDependency_1_2": deps[5],
            f"{prefix}bits_useRegCache_0": int(self.use_reg_cache[0]),
            f"{prefix}bits_useRegCache_1": int(self.use_reg_cache[1]),
            f"{prefix}bits_regCacheIdx_0": self.reg_cache_idx[0],
            f"{prefix}bits_regCacheIdx_1": self.reg_cache_idx[1],
        }


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable pre-edge inputs and post-edge outputs for one cycle."""

    cycle: int
    inputs: dict
    pre_outputs: dict
    post_outputs: dict

    @property
    def enq_ready(self) -> int:
        """Shared enqueue-ready value sampled before the active edge."""
        return self.pre_outputs["io_enq_0_ready"]

    @property
    def post_enq_ready(self) -> int:
        """Shared enqueue-ready value sampled after the active edge."""
        return self.post_outputs["io_enq_0_ready"]

    def deq_valid(self, port: int) -> int:
        """Return the post-edge valid state for one dequeue port."""
        if port not in (0, 1):
            raise ValueError("port must be 0 or 1")
        return self.post_outputs[f"io_deqDelay_{port}_valid"]

    @property
    def wakeup_valid(self) -> int:
        """Return the post-edge wakeup-output valid state."""
        return self.post_outputs["io_wakeupToIQ_0_valid"]

    def valid_counts(self) -> tuple[int, int]:
        """Return the two post-edge queue valid-count observations."""
        return (
            self.post_outputs["io_validCntDeqVec_0"],
            self.post_outputs["io_validCntDeqVec_1"],
        )

    def dequeue(self, port: int) -> "DequeueEvent":
        """Project the post-edge dequeue pins into one semantic event."""
        return DequeueEvent(cycle=self.cycle, port=port, snapshot=self)

    def wakeup(self) -> "WakeupEvent":
        """Project the post-edge wakeup pins into one semantic event."""
        return WakeupEvent(cycle=self.cycle, snapshot=self)


@dataclass(frozen=True)
class EnqueueAcceptance:
    """Result of offering one transaction through the shared enqueue ready."""

    uid: int
    lane: int
    cycle: int
    accepted: bool
    snapshot: CycleSnapshot


@dataclass(frozen=True)
class DequeueEvent:
    """One semantic dequeue event projected from a cycle snapshot."""

    port: int
    cycle: int
    snapshot: CycleSnapshot

    def __post_init__(self) -> None:
        if self.port not in (0, 1):
            raise ValueError("port must be 0 or 1")

    @property
    def valid(self) -> int:
        return self.snapshot.deq_valid(self.port)

    @property
    def rob_value(self) -> int:
        return self.snapshot.post_outputs[
            f"io_deqDelay_{self.port}_bits_robIdx_value"
        ]

    def valid_counts(self) -> tuple[int, int]:
        return self.snapshot.valid_counts()

    def payload(self) -> dict[str, Any]:
        """Return the payload fields compared by the independent model."""
        outputs = self.snapshot.post_outputs
        prefix = f"io_deqDelay_{self.port}_"
        og1_prefix = f"io_deqOg1Payload_{self.port}_"
        payload = {
            "fu_type": outputs[f"{prefix}bits_fuType"],
            "rob_flag": outputs[f"{prefix}bits_robIdx_flag"],
            "rob_value": outputs[f"{prefix}bits_robIdx_value"],
            "rob_is_former": outputs[f"{prefix}bits_robIdx_isFormer"],
            "channel": outputs[f"{prefix}bits_chanelIdx"],
            "ftq_flag": outputs[f"{prefix}bits_ftqIdx_flag"],
            "ftq_value": outputs[f"{prefix}bits_ftqIdx_value"],
            "ftq_offset": outputs[f"{prefix}bits_ftqOffset"],
            "data_source_0": outputs[f"{prefix}bits_dataSources_0_value"],
            "data_source_1": outputs[f"{prefix}bits_dataSources_1_value"],
            "exu_source_0": outputs[f"{prefix}bits_exuSources_0_value"],
            "exu_source_1": outputs[f"{prefix}bits_exuSources_1_value"],
            "load_dependency_0": outputs[f"{prefix}bits_loadDependency_0"],
            "load_dependency_1": outputs[f"{prefix}bits_loadDependency_1"],
            "load_dependency_2": outputs[f"{prefix}bits_loadDependency_2"],
            "is_rvc": outputs[f"{og1_prefix}isRVC"],
            "fu_op_type": outputs[f"{og1_prefix}fuOpType"],
            "sel_imm": outputs[f"{og1_prefix}selImm"],
            "imm": outputs[f"{og1_prefix}imm"],
            "psrc_0": outputs[f"{og1_prefix}psrc_0"],
            "psrc_1": outputs[f"{og1_prefix}psrc_1"],
        }
        if self.port == 0:
            payload["rf_wen"] = outputs[f"{prefix}bits_rfWen"]
            payload["pdest"] = outputs[f"{prefix}bits_pdest"]
        else:
            payload["pred_taken"] = outputs[f"{og1_prefix}predTaken"]
            payload["ras_action"] = outputs[f"{og1_prefix}rasAction"]
        return payload

    def payload_without_exu_sources(self) -> dict[str, Any]:
        """Return payload fields after dropping inferred EXU source encoding."""
        payload = self.payload()
        payload.pop("exu_source_0", None)
        payload.pop("exu_source_1", None)
        return payload


@dataclass(frozen=True)
class DeqResponse:
    """One observed valid dequeue transaction from the real DUT output."""

    port: int
    cycle: int
    snapshot: CycleSnapshot

    @property
    def valid(self) -> int:
        return self.snapshot.deq_valid(self.port)

    @property
    def rob_value(self) -> int:
        return self.snapshot.dequeue(self.port).rob_value

    def valid_counts(self) -> tuple[int, int]:
        return self.snapshot.valid_counts()

    def payload(self) -> dict[str, Any]:
        return self.snapshot.dequeue(self.port).payload()

    def payload_without_exu_sources(self) -> dict[str, Any]:
        return self.snapshot.dequeue(self.port).payload_without_exu_sources()


@dataclass(frozen=True)
class WakeupEvent:
    """One semantic wakeup-output event projected from a cycle snapshot."""

    cycle: int
    snapshot: CycleSnapshot

    @property
    def valid(self) -> int:
        return self.snapshot.wakeup_valid

    def payload(self) -> dict[str, Any]:
        """Return all wakeup fields, including the seven copied fanout lanes."""
        outputs: Mapping[str, int] = self.snapshot.post_outputs
        prefix = "io_wakeupToIQ_0_"
        return {
            "valid": outputs[f"{prefix}valid"],
            "rf_wen": outputs[f"{prefix}bits_rfWen"],
            "pdest": outputs[f"{prefix}bits_pdest"],
            "load_dependency_0": outputs[f"{prefix}bits_loadDependency_0"],
            "load_dependency_1": outputs[f"{prefix}bits_loadDependency_1"],
            "load_dependency_2": outputs[f"{prefix}bits_loadDependency_2"],
            "is0lat": outputs[f"{prefix}bits_is0Lat"],
            "rc_dest": outputs[f"{prefix}bits_rcDest"],
            "pdest_copies": tuple(
                outputs[f"{prefix}bits_pdestCopy_{index}"] for index in range(7)
            ),
            "rf_wen_copies": tuple(
                outputs[f"{prefix}bits_rfWenCopy_{index}"] for index in range(7)
            ),
            "load_dependency_copies": tuple(
                (
                    outputs[f"{prefix}bits_loadDependencyCopy_{index}_0"],
                    outputs[f"{prefix}bits_loadDependencyCopy_{index}_1"],
                    outputs[f"{prefix}bits_loadDependencyCopy_{index}_2"],
                )
                for index in range(7)
            ),
        }
