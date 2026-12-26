from toffee import Bin, CoverGroupDef, CoverPointDef


VALID_GATE = CoverGroupDef(
    "ecc.valid_gate",
    (
        CoverPointDef(
            "valid_level",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-VALID-GATE] 实测 io_valid 输入电平",
        ),
    ),
)

RESULT_DOMAIN = CoverGroupDef(
    "ecc.result_domain",
    (
        CoverPointDef(
            "observed_class",
            {
                "gated_zero": Bin.values(0),
                "no_error": Bin.values(1),
                "correctable_data_mask": Bin.values(2),
                "correctable_zero_mask": Bin.values(3),
                "uncorrectable_zero_mask": Bin.values(4),
            },
            description=(
                "[CK-VALID-GATE, CK-NO-ERROR, CK-SINGLE-DATA, CK-SINGLE-PARITY, "
                "CK-DOUBLE-ERROR, CK-ODD-GENERAL, CK-EVEN-NONZERO] "
                "实测公开输出结果域分类"
            ),
        ),
    ),
)

NO_ERROR = CoverGroupDef(
    "ecc.no_error",
    (
        CoverPointDef(
            "data_pattern",
            {
                "zero": Bin.values(0),
                "ones": Bin.values(1),
                "alt_a5": Bin.values(2),
                "alt_5a": Bin.values(3),
                "walking": Bin.values(4),
                "random": Bin.values(5),
            },
            description="[CK-NO-ERROR] 合法无错码字的数据模式类别",
        ),
    ),
)

SINGLE_DATA = CoverGroupDef(
    "ecc.single_data",
    (
        CoverPointDef(
            "data_bit",
            {f"bit{i}": Bin.values(i) for i in range(16)},
            description="[CK-SINGLE-DATA] 数据位单错位置 0..15",
        ),
    ),
)

SINGLE_PARITY = CoverGroupDef(
    "ecc.single_parity",
    (
        CoverPointDef(
            "parity_bit",
            {f"bit{i}": Bin.values(i) for i in range(16, 22)},
            description="[CK-SINGLE-PARITY] 校验位/整体奇偶位单错位置 16..21",
        ),
    ),
)

DOUBLE_ERROR = CoverGroupDef(
    "ecc.double_error",
    (
        CoverPointDef(
            "pair_kind",
            {
                "data_data": Bin.values(0),
                "data_parity": Bin.values(1),
                "parity_parity": Bin.values(2),
                "overall_involved": Bin.values(3),
            },
            description="[CK-DOUBLE-ERROR] 双比特错误类别",
        ),
    ),
)

ODD_GENERAL = CoverGroupDef(
    "ecc.odd_general",
    (
        CoverPointDef(
            "syndrome",
            {f"s{s}": Bin.values(s) for s in range(32)},
            description="[CK-ODD-GENERAL] 整体奇校验输入的 5-bit 校验子",
        ),
        CoverPointDef(
            "observed_mask_kind",
            {"zero": Bin.values(0), "one_hot": Bin.values(1)},
            description="[CK-ODD-GENERAL] 整体奇校验实测掩码形态",
        ),
    ),
)

EVEN_NONZERO = CoverGroupDef(
    "ecc.even_nonzero",
    (
        CoverPointDef(
            "syndrome",
            {f"s{s}": Bin.values(s) for s in range(1, 32)},
            description="[CK-EVEN-NONZERO] 整体偶校验且非零的 5-bit 校验子",
        ),
    ),
)

VALID_GATE_GROUP = VALID_GATE.instantiate("ecc.valid_gate")
RESULT_DOMAIN_GROUP = RESULT_DOMAIN.instantiate("ecc.result_domain")
NO_ERROR_GROUP = NO_ERROR.instantiate("ecc.no_error")
SINGLE_DATA_GROUP = SINGLE_DATA.instantiate("ecc.single_data")
SINGLE_PARITY_GROUP = SINGLE_PARITY.instantiate("ecc.single_parity")
DOUBLE_ERROR_GROUP = DOUBLE_ERROR.instantiate("ecc.double_error")
ODD_GENERAL_GROUP = ODD_GENERAL.instantiate("ecc.odd_general")
EVEN_NONZERO_GROUP = EVEN_NONZERO.instantiate("ecc.even_nonzero")

DEFS = {
    "ecc.valid_gate": VALID_GATE,
    "ecc.result_domain": RESULT_DOMAIN,
    "ecc.no_error": NO_ERROR,
    "ecc.single_data": SINGLE_DATA,
    "ecc.single_parity": SINGLE_PARITY,
    "ecc.double_error": DOUBLE_ERROR,
    "ecc.odd_general": ODD_GENERAL,
    "ecc.even_nonzero": EVEN_NONZERO,
}

GROUPS = {
    "ecc.valid_gate": VALID_GATE_GROUP,
    "ecc.result_domain": RESULT_DOMAIN_GROUP,
    "ecc.no_error": NO_ERROR_GROUP,
    "ecc.single_data": SINGLE_DATA_GROUP,
    "ecc.single_parity": SINGLE_PARITY_GROUP,
    "ecc.double_error": DOUBLE_ERROR_GROUP,
    "ecc.odd_general": ODD_GENERAL_GROUP,
    "ecc.even_nonzero": EVEN_NONZERO_GROUP,
}


def classify_result(valid, correctable, uncorrectable, mask):
    if valid == 0:
        if correctable == 0 and uncorrectable == 0 and mask == 0:
            return "gated_zero"
        return None
    if correctable == 0 and uncorrectable == 0 and mask == 0:
        return "no_error"
    if correctable == 1 and uncorrectable == 0:
        if mask == 0:
            return "correctable_zero_mask"
        if mask & (mask - 1) == 0:
            return "correctable_data_mask"
        return None
    if correctable == 0 and uncorrectable == 1 and mask == 0:
        return "uncorrectable_zero_mask"
    return None


_CLASS_IDS = {
    "gated_zero": 0,
    "no_error": 1,
    "correctable_data_mask": 2,
    "correctable_zero_mask": 3,
    "uncorrectable_zero_mask": 4,
}


def sample_result(valid, correctable, uncorrectable, mask):
    kind = classify_result(valid, correctable, uncorrectable, mask)
    if kind is not None:
        RESULT_DOMAIN_GROUP.sample({"observed_class": _CLASS_IDS[kind]})


def sample_valid_gate(valid):
    VALID_GATE_GROUP.sample({"valid_level": int(valid)})


def sample_no_error(pattern_id):
    NO_ERROR_GROUP.sample({"data_pattern": int(pattern_id)})


def sample_single_data(bit_index):
    SINGLE_DATA_GROUP.sample({"data_bit": int(bit_index)})


def sample_single_parity(bit_index):
    SINGLE_PARITY_GROUP.sample({"parity_bit": int(bit_index)})


def sample_double_error(pair_kind):
    DOUBLE_ERROR_GROUP.sample({"pair_kind": int(pair_kind)})


def sample_odd_general(syndrome, observed_mask):
    mask_kind = 0 if observed_mask == 0 else 1
    ODD_GENERAL_GROUP.sample(
        {"syndrome": int(syndrome), "observed_mask_kind": mask_kind}
    )


def sample_even_nonzero(syndrome):
    EVEN_NONZERO_GROUP.sample({"syndrome": int(syndrome)})


def sample_observation(valid, encoded, syndrome, correctable, uncorrectable, mask):
    sample_valid_gate(valid)
    sample_result(valid, correctable, uncorrectable, mask)
    if not valid:
        return
    if bin(encoded).count("1") % 2 == 1:
        sample_odd_general(syndrome, mask)
    elif syndrome:
        sample_even_nonzero(syndrome)
