"""Transaction types and independent expected-value helpers."""

from __future__ import annotations

from dataclasses import dataclass

FU_STU = 1 << 17
FU_MOU = 1 << 18
LEGAL_FU_TYPES = {FU_STU, FU_MOU}

SRC_IMM = 0
SRC_XP = 1


@dataclass(frozen=True)
class MicroOp:
    """One legal store-data micro-op offered to an enqueue port."""

    rob_idx: int
    rob_flag: int = 0
    rob_is_former: int = 0
    channel: int = 0
    fu_type: int = FU_STU
    fu_op_type: int = 0
    psrc: int = 1
    src_type: int = SRC_XP
    src_state: int = 1
    load_dep_0: int = 0
    load_dep_1: int = 0
    load_dep_2: int = 0
    use_reg_cache: int = 0
    reg_cache_idx: int = 0
    is_rvc: int = 0
    sq_idx_first: int = 0
    sq_idx_second: int = 0
    sq_idx: int = 0

    def __post_init__(self) -> None:
        checks = (
            ("rob_idx", self.rob_idx, 0xFF),
            ("rob_flag", self.rob_flag, 1),
            ("rob_is_former", self.rob_is_former, 1),
            ("channel", self.channel, 7),
            ("fu_op_type", self.fu_op_type, 0xFFF),
            ("psrc", self.psrc, 0xFF),
            ("src_type", self.src_type, 0xF),
            ("src_state", self.src_state, 1),
            ("load_dep_0", self.load_dep_0, 3),
            ("load_dep_1", self.load_dep_1, 3),
            ("load_dep_2", self.load_dep_2, 3),
            ("use_reg_cache", self.use_reg_cache, 1),
            ("reg_cache_idx", self.reg_cache_idx, 0x3F),
            ("is_rvc", self.is_rvc, 1),
            ("sq_idx_first", self.sq_idx_first, 1),
            ("sq_idx_second", self.sq_idx_second, 1),
            ("sq_idx", self.sq_idx, 0x3F),
        )
        for name, value, maximum in checks:
            if not 0 <= value <= maximum:
                raise ValueError(f"{name}={value} outside 0..{maximum}")
        if self.fu_type not in LEGAL_FU_TYPES:
            raise ValueError(f"fu_type={self.fu_type:#x} is outside stu/mou")

    @property
    def identity(self) -> tuple[int, int, int]:
        return (self.rob_flag, self.rob_idx, self.rob_is_former)

    def to_inputs(self, port: int) -> dict[str, int]:
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port {port}")
        prefix = f"io_enq_{port}_bits_"
        return {
            "io_enq_0_valid" if port == 0 else "io_enq_1_valid": 1,
            f"{prefix}isRVC": self.is_rvc,
            f"{prefix}srcType_0": self.src_type,
            f"{prefix}fuType": self.fu_type,
            f"{prefix}fuOpType": self.fu_op_type,
            f"{prefix}robIdx_flag": self.rob_flag,
            f"{prefix}robIdx_value": self.rob_idx,
            f"{prefix}robIdx_isFormer": self.rob_is_former,
            f"{prefix}chanelIdx": self.channel,
            f"{prefix}psrc_0": self.psrc,
            f"{prefix}srcState_0": self.src_state,
            f"{prefix}srcLoadDependency_0_0": self.load_dep_0,
            f"{prefix}srcLoadDependency_0_1": self.load_dep_1,
            f"{prefix}srcLoadDependency_0_2": self.load_dep_2,
            f"{prefix}useRegCache_0": self.use_reg_cache,
            f"{prefix}regCacheIdx_0": self.reg_cache_idx,
            f"{prefix}sqIdx_first_flag": self.sq_idx_first,
            f"{prefix}sqIdx_second_flag": self.sq_idx_second,
            f"{prefix}sqIdx_value": self.sq_idx,
        }

    def expected_data_source(self) -> int:
        if (self.src_type & 1) and self.psrc == 0:
            return 0
        if self.src_type == 0:
            return 4
        return 8

    def expected_deq_payload(self, *, rob_idx: int | None = None) -> dict[str, int]:
        data_source = self.expected_data_source()
        return {
            "io_deqDelay_0_bits_rcIdx_0": self.reg_cache_idx,
            "io_deqDelay_0_bits_fuType": self.fu_type,
            "io_deqDelay_0_bits_robIdx_flag": self.rob_flag,
            "io_deqDelay_0_bits_robIdx_value": self.rob_idx if rob_idx is None else rob_idx,
            "io_deqDelay_0_bits_robIdx_isFormer": self.rob_is_former,
            "io_deqDelay_0_bits_chanelIdx": self.channel,
            "io_deqDelay_0_bits_dataSources_0_value": data_source,
            "io_deqDelay_0_bits_loadDependency_0": 0,
            "io_deqDelay_0_bits_loadDependency_1": 0,
            "io_deqDelay_0_bits_loadDependency_2": 0,
        }

    def expected_og1_payload(self) -> dict[str, int]:
        return {
            "io_deqOg1Payload_0_isRVC": self.is_rvc,
            "io_deqOg1Payload_0_fuOpType": self.fu_op_type,
            "io_deqOg1Payload_0_psrc_0": self.psrc,
            "io_deqOg1Payload_0_sqIdx_first_flag": self.sq_idx_first,
            "io_deqOg1Payload_0_sqIdx_second_flag": self.sq_idx_second,
            "io_deqOg1Payload_0_sqIdx_value": self.sq_idx,
        }

    def expected_lrq_wakeup(self) -> dict[str, int]:
        return {
            "io_wakeupToLRQ_0_valid": 1,
            "io_wakeupToLRQ_0_bits_sqIdx_first_flag": self.sq_idx_first,
            "io_wakeupToLRQ_0_bits_sqIdx_second_flag": self.sq_idx_second,
            "io_wakeupToLRQ_0_bits_sqIdx_value": self.sq_idx,
        }
