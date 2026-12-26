from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


CHANNEL_DEF = CoverGroupDef(
    "mrg_channel",
    (
        CoverPointDef(
            "channel",
            {str(i): Bin.values(i) for i in range(4)},
            description="[CK-001, CK-003] 实际比较后命中的通道编号",
        ),
        CoverPointDef(
            "valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-001] 通道 io_in_i_valid 观察值",
        ),
        CoverPointDef(
            "ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-002] 通道 io_queryMQ_i_ready 观察值",
        ),
        CoverPointDef(
            "payload_shape",
            {
                "zero": Bin.values("zero"),
                "ones": Bin.values("ones"),
                "walking": Bin.values("walking"),
                "random": Bin.values("random"),
            },
            description="[CK-004] 通道 payload 向量形态",
        ),
    ),
    (
        CrossDef(
            "channel_x_valid",
            ("channel", "valid"),
            description="[CK-001, CK-003] 4 通道 × valid 取值交叉",
        ),
        CrossDef(
            "channel_x_ready",
            ("channel", "ready"),
            description="[CK-002] 4 通道 × ready 取值交叉",
        ),
    ),
    description="MissReadyGen 通道级 valid/ready/payload 覆盖",
)

FIELD_DEF = CoverGroupDef(
    "mrg_field",
    (
        CoverPointDef(
            "field_category",
            {
                "ch0_store_data": Bin.values("ch0_store_data"),
                "ch0_store_mask": Bin.values("ch0_store_mask"),
                "ch0_amo_data": Bin.values("ch0_amo_data"),
                "ch0_amo_cmp": Bin.values("ch0_amo_cmp"),
                "ch0_amo_mask": Bin.values("ch0_amo_mask"),
                "ch0_addr_vaddr": Bin.values("ch0_addr_vaddr"),
                "ch0_control": Bin.values("ch0_control"),
                "ch123_source": Bin.values("ch123_source"),
                "ch123_cmd": Bin.values("ch123_cmd"),
                "ch123_addr": Bin.values("ch123_addr"),
                "ch123_vaddr": Bin.values("ch123_vaddr"),
                "ch123_vaddrAlias": Bin.values("ch123_vaddrAlias"),
                "ch123_vaddrSet": Bin.values("ch123_vaddrSet"),
                "ch123_req_coh_state": Bin.values("ch123_req_coh_state"),
                "ch123_id": Bin.values("ch123_id"),
                "ch123_isBtoT": Bin.values("ch123_isBtoT"),
                "ch123_occupy_way": Bin.values("ch123_occupy_way"),
                "ch123_cancel": Bin.values("ch123_cancel"),
                "ch123_isSpecMiss": Bin.values("ch123_isSpecMiss"),
            },
            description="[CK-004] 通道 0 宽字段类别与通道 1..3 字段类别",
        ),
        CoverPointDef(
            "field_shape",
            {
                "zero": Bin.values("zero"),
                "ones": Bin.values("ones"),
                "walking": Bin.values("walking"),
                "random": Bin.values("random"),
            },
            description="[CK-004] 字段值形态：全零/全一/walking/随机",
        ),
    ),
    (
        CrossDef(
            "field_category_x_shape",
            ("field_category", "field_shape"),
            ignore=(
                ("ch123_isBtoT", "walking"),
                ("ch123_isBtoT", "random"),
                ("ch123_cancel", "walking"),
                ("ch123_cancel", "random"),
                ("ch123_isSpecMiss", "walking"),
                ("ch123_isSpecMiss", "random"),
                ("ch123_vaddrAlias", "random"),
                ("ch123_req_coh_state", "random"),
            ),
            max_auto_bins=128,
            description="[CK-004] 字段类别 × 值形态交叉",
        ),
    ),
    description="MissReadyGen 字段类别与值形态覆盖",
)

INDEPENDENCE_DEF = CoverGroupDef(
    "mrg_independence",
    (
        CoverPointDef(
            "valid_pattern",
            {
                "none": Bin.values("none"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
                "all_four": Bin.values("all_four"),
            },
            description="[CK-003] 4 路 valid 位图分类（无/单路/多路/全有效）",
        ),
        CoverPointDef(
            "ready_bitmap",
            {str(i): Bin.values(i) for i in range(16)},
            description="[CK-002] 4-bit io_queryMQ_ready 位图全部 16 种取值",
        ),
        CoverPointDef(
            "single_valid_channel",
            {
                "none": Bin.values("none"),
                "ch0": Bin.values("ch0"),
                "ch1": Bin.values("ch1"),
                "ch2": Bin.values("ch2"),
                "ch3": Bin.values("ch3"),
            },
            description="[CK-003] 单路有效时的通道归属或非单路状态",
        ),
    ),
    description="MissReadyGen 通道间独立性覆盖",
)

ZERO_STATE_DEF = CoverGroupDef(
    "mrg_zero_state",
    (
        CoverPointDef(
            "history_mode",
            {
                "hold": Bin.values("hold"),
                "change": Bin.values("change"),
                "replay": Bin.values("replay"),
            },
            description="[CK-005] 零状态组合语义观察模式：保持/切换/历史重放",
        ),
    ),
    description="MissReadyGen 零状态组合语义覆盖",
)

CHANNEL_COVERAGE = CHANNEL_DEF.instantiate("mrg.channel")
FIELD_COVERAGE = FIELD_DEF.instantiate("mrg.field")
INDEPENDENCE_COVERAGE = INDEPENDENCE_DEF.instantiate("mrg.independence")
ZERO_STATE_COVERAGE = ZERO_STATE_DEF.instantiate("mrg.zero_state")


def sample_channel(channel, valid, ready, payload_shape):
    CHANNEL_COVERAGE.sample(
        {
            "channel": int(channel),
            "valid": int(valid),
            "ready": int(ready),
            "payload_shape": payload_shape,
        }
    )


def sample_field(field_category, field_shape):
    FIELD_COVERAGE.sample(
        {
            "field_category": field_category,
            "field_shape": field_shape,
        }
    )


def sample_independence(valid_pattern, ready_bitmap, single_valid_channel):
    INDEPENDENCE_COVERAGE.sample(
        {
            "valid_pattern": valid_pattern,
            "ready_bitmap": int(ready_bitmap),
            "single_valid_channel": single_valid_channel,
        }
    )


def sample_zero_state(history_mode):
    ZERO_STATE_COVERAGE.sample({"history_mode": history_mode})
