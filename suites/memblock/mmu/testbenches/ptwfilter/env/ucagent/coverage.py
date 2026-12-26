from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COV_IN = CoverGroupDef(
    "COV-IN",
    (
        CoverPointDef(
            "legal_submission",
            {"known_legal_ask": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-ENV] 合法提交沿的 ask 键与 ctx/walk-ready 标记均为已知确定值且复位已释放、"
                "冲刷链已排空；计数来源：实际激励输入历史与会话前提，观察提交沿的 ask/ctx/ready/reply 已知性"
            ),
        ),
        CoverPointDef(
            "alloc_outcome",
            {
                "empty": Bin.values("empty"),
                "duplicate": Bin.values("duplicate"),
                "full": Bin.values("full"),
                "covered": Bin.values("covered"),
            },
            goal=100.0,
            description=(
                "[CK-IN] 有效 ask 提交沿按沿前八槽与已寄存响应的分配结果：空槽分配/重复键/满表/覆盖抑制；"
                "计数来源：独立 ORACLE-TABLE 沿前状态判定加实际 ask 输入，不含复位提交"
            ),
        ),
        CoverPointDef(
            "duplicate_marker",
            {
                "unsent": Bin.values("unsent"),
                "sent": Bin.values("sent"),
            },
            iff=Iff.equals("alloc_outcome", "duplicate"),
            goal=100.0,
            description=(
                "[CK-IN] 重复键所在槽的已发/未发标记；计数来源：沿前独立参考表槽 sent 标记与真实重复 ask"
            ),
        ),
        CoverPointDef(
            "same_edge_release",
            {
                "no_release": Bin.values(0),
                "release": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-IN] 提交沿同拍是否有匹配返回释放槽位；计数来源：独立 ORACLE-HIT 命中集合与沿前参考表"
            ),
        ),
    ),
    (
        CrossDef(
            "full_x_same_edge_release",
            ("alloc_outcome", "same_edge_release"),
            include=(("full", "release"),),
            description="[CK-IN] 满表与同沿释放交叉：满表同沿有匹配返回释放仍不新增记录",
        ),
        CrossDef(
            "duplicate_x_marker",
            ("alloc_outcome", "duplicate_marker"),
            include=(("duplicate", "unsent"), ("duplicate", "sent")),
            description="[CK-IN] 重复键与已发/未发标记交叉：已发与未发槽都参与去重",
        ),
    ),
    iff=Iff.equals("sample_valid", 1),
    goal=100.0,
    description=(
        "COV-IN (P-ALLOC, FC-IN, CK-ENV/CK-IN): 有效 ask 提交沿的分配结果分箱与交叉；"
        "观察信号/事务属性为 ask valid/vpn/s2xlate/getGpa、沿前参考表占用与已寄存响应匹配；"
        "计数来源：实际激励与独立预期分类，忽略复位提交；命中只表示情况出现，正确性由比较与断言判定"
    ),
)


COV_SEND = CoverGroupDef(
    "COV-SEND",
    (
        CoverPointDef(
            "send_event",
            {
                "empty": Bin.values("empty"),
                "hold": Bin.values("hold"),
                "switch": Bin.values("switch"),
                "accept": Bin.values("accept"),
            },
            goal=100.0,
            description=(
                "[CK-SEND] 每拍 walk 候选分类：无候选空选/等待保持/等待换选/valid&&ready 接受；"
                "计数来源：DUT 实测 walk valid/vpn/s2xlate 与 ready 握手沿、沿前独立参考表最低未发候选；"
                "空选不比载荷，等待不要求握手"
            ),
        ),
        CoverPointDef(
            "wait_candidate_context",
            {
                "no_wait": Bin.values("no_wait"),
                "wait_hold": Bin.values("wait_hold"),
                "wait_lower_join": Bin.values("wait_lower_join"),
            },
            goal=100.0,
            description=(
                "[CK-WAIT] 等待期间候选上下文：未等待/保持/低编号槽加入导致下一等待拍换选；"
                "计数来源：DUT 实测等待拍 walk 载荷轨迹与沿前独立参考表候选集合"
            ),
        ),
    ),
    (
        CrossDef(
            "wait_x_lower_join",
            ("send_event", "wait_candidate_context"),
            include=(("switch", "wait_lower_join"),),
            description="[CK-WAIT] 等待期间低槽加入与换选交叉：高槽等待时补入低槽后下一等待拍换选最低候选",
        ),
    ),
    iff=Iff.equals("sample_valid", 1),
    goal=100.0,
    description=(
        "COV-SEND (P-ISSUE, FC-SEND, CK-SEND/CK-WAIT): 每拍 walk 候选、等待保持/换选与握手接受分箱及交叉；"
        "观察信号/事务属性为 walk valid/vpn/s2xlate、ready 握手沿与沿前参考表最低未发槽；"
        "计数来源：实际激励握手与独立预期选择分类；命中只表示情况出现，正确性由比较与断言判定"
    ),
)


COV_HIT = CoverGroupDef(
    "COV-HIT",
    (
        CoverPointDef(
            "hit_count",
            {
                "zero": Bin.values(0),
                "single": Bin.values(1),
                "multi": Bin.range(2, 8),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 寄存有效响应在比较拍的命中槽数分类：零/单/多命中；"
                "计数来源：独立 ORACLE-HIT 命中集合与 DUT 实测 fill valid 比较拍，无命中也采样"
            ),
        ),
        CoverPointDef(
            "exception_response",
            {
                "clean": Bin.values(0),
                "fault_or_entry_invalid": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 响应携带页故障/访问故障/全局故障或 S1 entry_v=0 的异常条件；"
                "计数来源：寄存响应载荷实测快照，异常位不门控命中"
            ),
        ),
        CoverPointDef(
            "reply_stream",
            {
                "single_return": Bin.values(0),
                "consecutive_return": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 连续有效 reply 返回与单笔返回分类；计数来源：相邻拍 reply valid 历史与寄存响应有效拍"
            ),
        ),
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            goal=100.0,
            description="[CK-HIT] 有效响应 s2xlate 模式 0/1/2/3；计数来源：寄存响应载荷与比较拍槽模式",
        ),
        CoverPointDef(
            "effective_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 有效地址比较级别 L=0/1/2/3；计数来源：寄存响应级别字段，模式 3 取 S1/S2 较小值"
            ),
        ),
        CoverPointDef(
            "entry_n",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            goal=100.0,
            description="[CK-HIT] 有效 N 位 0/1；计数来源：寄存响应 N 字段及模式 3 有效 N 公式",
        ),
        CoverPointDef(
            "low_bits_differ",
            {
                "same": Bin.values(0),
                "differ": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 响应地址与槽 VPN 在低位忽略段是否存在差异；"
                "计数来源：寄存响应载荷、槽 VPN 与独立地址比较范围划分"
            ),
        ),
        CoverPointDef(
            "g_flag",
            {
                "g0": Bin.values(0),
                "g1": Bin.values(1),
            },
            goal=100.0,
            description="[CK-HIT] S1 全局权限位 G=0/1；计数来源：寄存响应 S1 perm_g 实测字段",
        ),
        CoverPointDef(
            "ident_match",
            {
                "mismatch": Bin.values(0),
                "match": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 响应标识条件与比较拍实时 ctx 是否匹配；计数来源：寄存响应标识、比较拍实时 ctx "
                "标识与独立 ORACLE-MATCH 标识条件"
            ),
        ),
        CoverPointDef(
            "index_applicable",
            {
                "not_applicable": Bin.values(0),
                "applicable": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-HIT] 模式 0 且 L=0/N=0 的索引判定是否适用；计数来源：寄存响应模式/级别/N 与独立模式表"
            ),
        ),
        CoverPointDef(
            "valididx_selected",
            {
                "selected_false": Bin.values(0),
                "selected_true": Bin.values(1),
            },
            iff=Iff.equals("index_applicable", 1),
            goal=100.0,
            description=(
                "[CK-HIT] 模式 0 L=0/N=0 时槽 VPN 低位选中 valididx 为真/假；"
                "计数来源：寄存响应 valididx 载荷与沿前参考表槽 VPN 低位"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_x_level",
            ("mode", "effective_level"),
            description="[CK-HIT] 模式×有效级别合法交叉：四种模式与 L=0/1/2/3 的组合",
        ),
        CrossDef(
            "n_x_low_bits",
            ("entry_n", "low_bits_differ"),
            description="[CK-HIT] N×低位差异合法交叉：N=0/1 与低位相同/不同的组合",
        ),
        CrossDef(
            "g_x_ident",
            ("g_flag", "ident_match"),
            description="[CK-HIT] G×标识匹配变化合法交叉：G=0/1 与标识匹配/不匹配的组合",
        ),
        CrossDef(
            "index_x_selected",
            ("index_applicable", "valididx_selected"),
            include=(("applicable", "selected_false"), ("applicable", "selected_true")),
            description="[CK-HIT] 索引有效与否交叉：模式 0 L=0/N=0 时选中 valididx 为真/假",
        ),
    ),
    iff=Iff.equals("sample_valid", 1),
    goal=100.0,
    description=(
        "COV-HIT (P-RETURN, FC-HIT, CK-HIT): reply 寄存后下一拍比较的分类与合法交叉；"
        "观察信号/事务属性为寄存响应全部匹配字段、比较拍实时 ctx、沿前参考表与独立 ORACLE-HIT 命中集合；"
        "无命中仍采样，忽略跨复位样本；计数来源：DUT 实测比较拍与独立预期命中集合；"
        "命中只表示情况出现，正确性由整份字段比较判定"
    ),
)


COV_CLEAR = CoverGroupDef(
    "COV-CLEAR",
    (
        CoverPointDef(
            "clear_cause",
            {
                "reset": Bin.values("reset"),
                "sfence": Bin.values("sfence"),
                "satp_changed": Bin.values("satp_changed"),
                "vsatp_changed": Bin.values("vsatp_changed"),
                "hgatp_changed": Bin.values("hgatp_changed"),
                "priv_virt_changed": Bin.values("priv_virt_changed"),
            },
            goal=100.0,
            description=(
                "[CK-CLEAR] 清表来源：异步复位与五源冲刷事件；"
                "计数来源：实际 reset/ctx 事件激励与独立延迟链判定本次清表来源"
            ),
        ),
        CoverPointDef(
            "clear_family",
            {
                "reset": Bin.values("reset"),
                "flush": Bin.values("flush"),
            },
            goal=100.0,
            description="[CK-CLEAR] 清表类别：异步复位或延迟冲刷清表；计数来源：实际复位/事件历史与独立延迟链预测",
        ),
        CoverPointDef(
            "continuous_flush",
            {
                "single_flush": Bin.values(0),
                "consecutive_flush": Bin.values(1),
            },
            iff=Iff.equals("clear_is_flush", 1),
            goal=100.0,
            description=(
                "[CK-CLEAR] 连续冲刷事件/连续清表沿与单次冲刷分类；"
                "计数来源：实际 ctx 事件逐拍历史与独立两级延迟链预测"
            ),
        ),
        CoverPointDef(
            "in_flight_at_clear",
            {
                "no_in_flight": Bin.values(0),
                "in_flight": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-CLEAR] 清表时存在在途有效记录与否；计数来源：沿前独立参考表占用与真实清表沿"
            ),
        ),
        CoverPointDef(
            "alloc_at_clear",
            {
                "no_alloc": Bin.values(0),
                "alloc_same_edge": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-CLEAR] 清表沿同拍是否提交有效 ask；计数来源：真实 ask valid 激励与独立清表沿"
            ),
        ),
        CoverPointDef(
            "handshake_at_clear",
            {
                "no_handshake": Bin.values(0),
                "handshake_same_edge": Bin.values(1),
            },
            goal=100.0,
            description=(
                "[CK-CLEAR] 清表沿同拍是否发生 walk valid&&ready 握手；计数来源：DUT 实测 walk 握手沿与独立清表沿"
            ),
        ),
    ),
    (
        CrossDef(
            "clear_x_in_flight",
            ("clear_family", "in_flight_at_clear"),
            include=(("flush", "in_flight"), ("reset", "in_flight")),
            description="[CK-CLEAR] 取消×在途交叉：冲刷清表与异步复位时存在在途有效记录",
        ),
        CrossDef(
            "clear_x_alloc",
            ("clear_family", "alloc_at_clear"),
            include=(("flush", "alloc_same_edge"),),
            description="[CK-CLEAR] 取消×分配交叉：冲刷清表沿同拍提交有效 ask 不保留新记录",
        ),
        CrossDef(
            "clear_x_handshake",
            ("clear_family", "handshake_at_clear"),
            include=(("flush", "handshake_same_edge"),),
            description="[CK-CLEAR] 取消×握手交叉：冲刷清表沿前当拍仍可完成 walk 握手",
        ),
    ),
    iff=Iff.equals("sample_valid", 1),
    goal=100.0,
    description=(
        "COV-CLEAR (P-CLEAR, FC-FLUSH, CK-CLEAR): 异步复位与五源冲刷延迟清表分类、连续冲刷及取消竞争；"
        "观察信号/事务属性为 reset、五源 ctx 事件历史与实时延迟链、沿前参考表、ask/walk 握手与重提；"
        "排除延迟历史未知样本；计数来源：实际激励/复位事件与独立延迟链及参考表预期；"
        "命中只表示情况出现，时序正确性由比较与断言判定"
    ),
)


COVERAGE_DEFINITIONS = {
    "COV-IN": COV_IN,
    "COV-SEND": COV_SEND,
    "COV-HIT": COV_HIT,
    "COV-CLEAR": COV_CLEAR,
}


@dataclass(frozen=True)
class CycleObservation:
    cycle: int = 0
    ask_valid: int = 0
    reset_active: int = 0
    inputs_known: int = 1
    flush_chain_drained: int = 1
    alloc_outcome: str = "none"
    duplicate_marker: str = "unsent"
    same_edge_release: int = 0
    send_event: str = "empty"
    wait_candidate_context: str = "no_wait"
    compare_valid: int = 0
    reset_span: int = 0
    hit_count: int = 0
    exception_present: int = 0
    consecutive_reply: int = 0
    mode: int = 0
    effective_level: int = 0
    entry_n: int = 0
    low_bits_differ: int = 0
    g_flag: int = 0
    ident_match: int = 0
    index_applicable: int = 0
    index_selected_true: int = 0
    clear_source: str = "none"
    clear_family: str = "flush"
    clear_is_flush: int = 0
    consecutive_flush: int = 0
    clear_in_flight: int = 0
    clear_alloc_same_edge: int = 0
    clear_handshake_same_edge: int = 0
    delay_history_known: int = 1


def _as_observation(observation: CycleObservation | Mapping[str, Any]) -> CycleObservation:
    if isinstance(observation, CycleObservation):
        return observation
    return CycleObservation(**dict(observation))


class PTWFilterCoverage:
    def __init__(self, scope: str = "PTWFilter", *, capture: bool = True) -> None:
        self.cov_in = COV_IN.instantiate(f"{scope}.COV-IN", capture=capture)
        self.cov_send = COV_SEND.instantiate(f"{scope}.COV-SEND", capture=capture)
        self.cov_hit = COV_HIT.instantiate(f"{scope}.COV-HIT", capture=capture)
        self.cov_clear = COV_CLEAR.instantiate(f"{scope}.COV-CLEAR", capture=capture)

    @property
    def groups(self) -> tuple[Any, ...]:
        return (self.cov_in, self.cov_send, self.cov_hit, self.cov_clear)

    def by_coverage_id(self) -> dict[str, Any]:
        return {
            "COV-IN": self.cov_in,
            "COV-SEND": self.cov_send,
            "COV-HIT": self.cov_hit,
            "COV-CLEAR": self.cov_clear,
        }

    def sample_cycle(self, observation: CycleObservation | Mapping[str, Any]) -> None:
        obs = _as_observation(observation)
        sample_in = bool(obs.ask_valid and not obs.reset_active)
        sample_send = bool(not obs.reset_active)
        sample_hit = bool(obs.compare_valid and not obs.reset_span)
        sample_clear = bool(obs.delay_history_known and obs.clear_source != "none")

        self.cov_in.sample(
            {
                "sample_valid": int(sample_in),
                "legal_submission": int(
                    bool(
                        sample_in
                        and obs.inputs_known
                        and obs.flush_chain_drained
                        and not obs.reset_active
                    )
                ),
                "alloc_outcome": obs.alloc_outcome,
                "duplicate_marker": obs.duplicate_marker,
                "same_edge_release": int(obs.same_edge_release),
            }
        )
        self.cov_send.sample(
            {
                "sample_valid": int(sample_send),
                "send_event": obs.send_event,
                "wait_candidate_context": obs.wait_candidate_context,
            }
        )
        self.cov_hit.sample(
            {
                "sample_valid": int(sample_hit),
                "hit_count": int(obs.hit_count),
                "exception_response": int(obs.exception_present),
                "reply_stream": int(obs.consecutive_reply),
                "mode": int(obs.mode),
                "effective_level": int(obs.effective_level),
                "entry_n": int(obs.entry_n),
                "low_bits_differ": int(obs.low_bits_differ),
                "g_flag": int(obs.g_flag),
                "ident_match": int(obs.ident_match),
                "index_applicable": int(obs.index_applicable),
                "valididx_selected": int(obs.index_selected_true),
            }
        )
        self.cov_clear.sample(
            {
                "sample_valid": int(sample_clear),
                "clear_cause": obs.clear_source,
                "clear_family": obs.clear_family,
                "continuous_flush": int(obs.consecutive_flush),
                "clear_is_flush": int(obs.clear_is_flush),
                "in_flight_at_clear": int(obs.clear_in_flight),
                "alloc_at_clear": int(obs.clear_alloc_same_edge),
                "handshake_at_clear": int(obs.clear_handshake_same_edge),
            }
        )

    def reports(self) -> dict[str, dict[str, Any]]:
        return {coverage_id: group.report() for coverage_id, group in self.by_coverage_id().items()}


def create_coverage(scope: str = "PTWFilter", *, capture: bool = True) -> PTWFilterCoverage:
    return PTWFilterCoverage(scope, capture=capture)


def sample_cycle(
    coverage: PTWFilterCoverage,
    observation: CycleObservation | Mapping[str, Any],
) -> None:
    coverage.sample_cycle(observation)


SAMPLE_ENTRY = "PTWFilterCoverage.sample_cycle"
