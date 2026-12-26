
from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


DATA_XOR_COVER = CoverGroupDef(
    "data_xor",
    (
        CoverPointDef(
            "mask_pattern",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "single_bit_lsb": Bin.values("single_bit_lsb"),
                "single_bit_msb": Bin.values("single_bit_msb"),
                "alternating": Bin.values("alternating"),
                "half": Bin.values("half"),
                "random_other": Bin.values("random_other"),
            },
            description="[CK-DATA-XOR] 32 路 data 掩码模式分类，比较后按输入掩码模式采样",
        ),
        CoverPointDef(
            "control_state",
            {
                "reset_high": Bin.values("reset_high"),
                "reset_low_tag_disabled": Bin.values("reset_low_tag_disabled"),
                "reset_low_tag_enabled": Bin.values("reset_low_tag_enabled"),
            },
            description="[CK-DATA-XOR] data 组合输出在 reset 与 io_tagEnable 不同状态下的比较后采样",
        ),
        CoverPointDef(
            "lane",
            {f"lane_{i}": Bin.values(i) for i in range(32)},
            description="[CK-DATA-XOR] 逐通道比较 io_correctedData_i 与独立 XOR 预期后采样通道索引",
        ),
    ),
    (
        CrossDef(
            "mask_x_control",
            ("mask_pattern", "control_state"),
            description="[CK-DATA-XOR] 掩码模式与控制状态交叉，验证组合输出不依赖控制信号",
        ),
    ),
    description="[CK-DATA-XOR] data 通路逐位异或功能覆盖",
)


TAG_CORRECT_COVER = CoverGroupDef(
    "tag_correct",
    (
        CoverPointDef(
            "capture_phase",
            {
                "first_capture": Bin.values("first_capture"),
                "update_capture": Bin.values("update_capture"),
            },
            description="[CK-TAG-CORRECT] tag 首次捕获与再次更新捕获的独立比较后采样",
        ),
        CoverPointDef(
            "tag_pattern",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "single_bit_lsb": Bin.values("single_bit_lsb"),
                "single_bit_msb": Bin.values("single_bit_msb"),
                "alternating": Bin.values("alternating"),
                "half": Bin.values("half"),
                "random_other": Bin.values("random_other"),
            },
            description="[CK-TAG-CORRECT] 36-bit tag/掩码模式分类，比较后采样",
        ),
        CoverPointDef(
            "lane",
            {f"tag_{i}": Bin.values(i) for i in range(4)},
            description="[CK-TAG-CORRECT] 逐通道比较 io_correctedTag_i 与独立 XOR 预期后采样",
        ),
    ),
    (
        CrossDef(
            "capture_phase_x_lane",
            ("capture_phase", "lane"),
            description="[CK-TAG-CORRECT] 首次与更新捕获覆盖全部 tag 通道",
        ),
    ),
    description="[CK-TAG-CORRECT] tag 捕获与纠错功能覆盖",
)


TAG_HOLD_COVER = CoverGroupDef(
    "tag_hold",
    (
        CoverPointDef(
            "hold_edges",
            {
                "one_edge": Bin.values("one_edge"),
                "multi_edge": Bin.values("multi_edge"),
            },
            description="[CK-TAG-HOLD] 未使能保持跨越单/多个上升沿的比较后采样",
        ),
        CoverPointDef(
            "input_changed",
            {
                "changed": Bin.values("changed"),
                "unchanged": Bin.values("unchanged"),
            },
            description="[CK-TAG-HOLD] 保持期间输入变化与不变的比较后采样",
        ),
        CoverPointDef(
            "lane",
            {f"tag_{i}": Bin.values(i) for i in range(4)},
            description="[CK-TAG-HOLD] 逐通道比较保持值后采样",
        ),
    ),
    (
        CrossDef(
            "hold_x_input",
            ("hold_edges", "input_changed"),
            description="[CK-TAG-HOLD] 保持拍数与输入变化的交叉",
        ),
    ),
    description="[CK-TAG-HOLD] tag 保持功能覆盖",
)


TAG_RESET_COVER = CoverGroupDef(
    "tag_reset",
    (
        CoverPointDef(
            "reset_phase",
            {
                "async_before_edge": Bin.values("async_before_edge"),
                "deassert_hold": Bin.values("deassert_hold"),
                "recover_capture": Bin.values("recover_capture"),
            },
            description="[CK-TAG-RESET] 复位断言后下一沿前、撤销后保持与再捕获三阶段比较后采样",
        ),
        CoverPointDef(
            "lane",
            {f"tag_{i}": Bin.values(i) for i in range(4)},
            description="[CK-TAG-RESET] 逐通道比较 io_correctedTag_i 复位行为后采样",
        ),
    ),
    (
        CrossDef(
            "phase_x_lane",
            ("reset_phase", "lane"),
            description="[CK-TAG-RESET] 复位三阶段覆盖全部 tag 通道",
        ),
    ),
    description="[CK-TAG-RESET] tag 异步复位功能覆盖",
)


DATA_XOR = DATA_XOR_COVER.instantiate("DCacheEccCorrect.data_xor")
TAG_CORRECT = TAG_CORRECT_COVER.instantiate("DCacheEccCorrect.tag_correct")
TAG_HOLD = TAG_HOLD_COVER.instantiate("DCacheEccCorrect.tag_hold")
TAG_RESET = TAG_RESET_COVER.instantiate("DCacheEccCorrect.tag_reset")


def sample_data_xor(mask_pattern, control_state, lane):
    DATA_XOR.sample(
        {
            "mask_pattern": mask_pattern,
            "control_state": control_state,
            "lane": lane,
        }
    )


def sample_tag_correct(capture_phase, tag_pattern, lane):
    TAG_CORRECT.sample(
        {
            "capture_phase": capture_phase,
            "tag_pattern": tag_pattern,
            "lane": lane,
        }
    )


def sample_tag_hold(hold_edges, input_changed, lane):
    TAG_HOLD.sample(
        {
            "hold_edges": hold_edges,
            "input_changed": input_changed,
            "lane": lane,
        }
    )


def sample_tag_reset(reset_phase, lane):
    TAG_RESET.sample(
        {
            "reset_phase": reset_phase,
            "lane": lane,
        }
    )
