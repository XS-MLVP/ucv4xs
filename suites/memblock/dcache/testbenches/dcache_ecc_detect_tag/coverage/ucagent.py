
from toffee import Bin, CoverGroupDef, CoverPointDef

BACKGROUNDS = ("zero", "ones", "single_bit", "alternating", "random")


def _background_bins():
    return {name: Bin.values(index) for index, name in enumerate(BACKGROUNDS)}


def _flag_points(correctable_bin, uncorrectable_bin, description_prefix):
    return (
        CoverPointDef(
            "correctable",
            {correctable_bin: Bin.values(int(correctable_bin == "asserted"))},
            description=f"[{description_prefix}] 实测 io_correctable={int(correctable_bin == 'asserted')}",
        ),
        CoverPointDef(
            "uncorrectable",
            {uncorrectable_bin: Bin.values(int(uncorrectable_bin == "asserted"))},
            description=f"[{description_prefix}] 实测 io_uncorrectable={int(uncorrectable_bin == 'asserted')}",
        ),
    )


def _zero_mask_point(description_prefix):
    return CoverPointDef(
        "error_mask",
        {"zero": Bin.values(0)},
        description=f"[{description_prefix}] 实测 io_errorMask=0",
    )


FG_NOERROR_DEF = CoverGroupDef(
    "fg_noerror",
    (
        CoverPointDef(
            "background",
            _background_bins(),
            description="[CK-NOERR] 合法无错码字实际数据背景类别",
        ),
        *_flag_points("deasserted", "deasserted", "CK-NOERR"),
        _zero_mask_point("CK-NOERR"),
    ),
    description="无错合法码字分类覆盖（FG-NOERROR / ECC-NOERR）；计数来源：同一事务独立比较后由 sample_noerror 采集 DUT 实测输出",
)

FG_SEC_DATA_DEF = CoverGroupDef(
    "fg_sec_data",
    (
        CoverPointDef(
            "data_bit",
            {f"bit_{j}": Bin.values(j) for j in range(36)},
            description="[CK-SEC-DATA] 实际施加的单数据位翻转位置 j=0..35",
        ),
        CoverPointDef(
            "background",
            _background_bins(),
            description="[CK-SEC-DATA] 实际数据背景类别",
        ),
        *_flag_points("asserted", "deasserted", "CK-SEC-DATA"),
        CoverPointDef(
            "error_mask",
            {f"bit_{j}": Bin.values(1 << j) for j in range(36)},
            description="[CK-SEC-DATA] 实测 io_errorMask 为对应数据位 j 的 36 bit 独热掩码",
        ),
    ),
    description="单数据位翻转分类与掩码覆盖（FG-SEC / ECC-SEC-DATA）；计数来源：同一事务独立比较后由 sample_sec_data 采集 DUT 实测输出",
)

FG_SEC_CHECK_DEF = CoverGroupDef(
    "fg_sec_check",
    (
        CoverPointDef(
            "check_bit",
            {
                "p1_bit36": Bin.values(0),
                "p2_bit37": Bin.values(1),
                "p4_bit38": Bin.values(2),
                "p8_bit39": Bin.values(3),
                "p16_bit40": Bin.values(4),
                "p32_bit41": Bin.values(5),
            },
            description="[CK-SEC-CHECK] 实际施加的单 Hamming 校验位翻转位置（bit36..41）",
        ),
        CoverPointDef(
            "background",
            _background_bins(),
            description="[CK-SEC-CHECK] 实际数据背景类别",
        ),
        *_flag_points("asserted", "deasserted", "CK-SEC-CHECK"),
        _zero_mask_point("CK-SEC-CHECK"),
    ),
    description="单 Hamming 校验位翻转覆盖（FG-SEC / ECC-SEC-CHECK）；计数来源：同一事务独立比较后由 sample_sec_check 采集 DUT 实测输出",
)

FG_SEC_OVERALL_DEF = CoverGroupDef(
    "fg_sec_overall",
    (
        CoverPointDef(
            "overall_flip",
            {"bit42_unset_to_flipped": Bin.values(1)},
            description="[CK-SEC-OVERALL] 实际施加整体校验位 bit42 翻转",
        ),
        CoverPointDef(
            "background",
            _background_bins(),
            description="[CK-SEC-OVERALL] 实际数据背景类别",
        ),
        *_flag_points("asserted", "deasserted", "CK-SEC-OVERALL"),
        _zero_mask_point("CK-SEC-OVERALL"),
    ),
    description="整体校验位翻转覆盖（FG-SEC / ECC-SEC-OVERALL）；计数来源：同一事务独立比较后由 sample_sec_overall 采集 DUT 实测输出",
)

FG_DED_DEF = CoverGroupDef(
    "fg_ded",
    (
        CoverPointDef(
            "pair_class",
            {
                "data_data": Bin.values(0),
                "data_check": Bin.values(1),
                "check_check": Bin.values(2),
                "with_overall": Bin.values(3),
            },
            description="[CK-DED] 实际施加双 bit 翻转组合类别",
        ),
        *_flag_points("deasserted", "asserted", "CK-DED"),
        _zero_mask_point("CK-DED"),
    ),
    description="双 bit 不可纠正检测覆盖（FG-DED / ECC-DED）；计数来源：同一事务独立比较后由 sample_ded 采集 DUT 实测输出",
)

FG_VALID_DEF = CoverGroupDef(
    "fg_valid_gate",
    (
        CoverPointDef(
            "encoded_class",
            {
                "clean": Bin.values(0),
                "single_data": Bin.values(1),
                "single_check": Bin.values(2),
                "double": Bin.values(3),
                "all_ones": Bin.values(4),
                "random": Bin.values(5),
            },
            description="[CK-VALID-GATE] io_valid=0 时实际驱动的编码字类别",
        ),
        *_flag_points("deasserted", "deasserted", "CK-VALID-GATE"),
        _zero_mask_point("CK-VALID-GATE"),
    ),
    description="输入有效门控覆盖（FG-VALID / ECC-VALID-GATE）；计数来源：同一事务独立比较后由 sample_valid_gate 采集 DUT 实测输出",
)

NOERROR_GROUP = FG_NOERROR_DEF.instantiate("dcache_ecc.fg_noerror")
SEC_DATA_GROUP = FG_SEC_DATA_DEF.instantiate("dcache_ecc.fg_sec_data")
SEC_CHECK_GROUP = FG_SEC_CHECK_DEF.instantiate("dcache_ecc.fg_sec_check")
SEC_OVERALL_GROUP = FG_SEC_OVERALL_DEF.instantiate("dcache_ecc.fg_sec_overall")
DED_GROUP = FG_DED_DEF.instantiate("dcache_ecc.fg_ded")
VALID_GATE_GROUP = FG_VALID_DEF.instantiate("dcache_ecc.fg_valid_gate")

FORMAL_GROUPS = (
    NOERROR_GROUP,
    SEC_DATA_GROUP,
    SEC_CHECK_GROUP,
    SEC_OVERALL_GROUP,
    DED_GROUP,
    VALID_GATE_GROUP,
)


def sample_noerror(background, correctable, uncorrectable, error_mask):
    NOERROR_GROUP.sample(
        {
            "background": background,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )


def sample_sec_data(bit_index, background, correctable, uncorrectable, error_mask):
    SEC_DATA_GROUP.sample(
        {
            "data_bit": bit_index,
            "background": background,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )


def sample_sec_check(check_index, background, correctable, uncorrectable, error_mask):
    SEC_CHECK_GROUP.sample(
        {
            "check_bit": check_index,
            "background": background,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )


def sample_sec_overall(background, correctable, uncorrectable, error_mask):
    SEC_OVERALL_GROUP.sample(
        {
            "overall_flip": 1,
            "background": background,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )


def sample_ded(pair_class, correctable, uncorrectable, error_mask):
    DED_GROUP.sample(
        {
            "pair_class": pair_class,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )


def sample_valid_gate(encoded_class, correctable, uncorrectable, error_mask):
    VALID_GATE_GROUP.sample(
        {
            "encoded_class": encoded_class,
            "correctable": correctable,
            "uncorrectable": uncorrectable,
            "error_mask": error_mask,
        }
    )
