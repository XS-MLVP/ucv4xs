"""Functional coverage definitions and sampling entry points for L2TlbPrefetch.

Traceability to the design and verification specifications:

* ``COV-SEND`` / ``FC-SEND`` / ``CK-SEND`` -- ``ut_project/docs/spec/design/L2TlbPrefetch.md``
  and ``ut_project/docs/spec/verification/L2TlbPrefetch.md`` scenarios
  ``S-SEND-EMPTY-LOAD``, ``S-SEND-BOUNDARY-WRAP``, ``S-SEND-WAIT-IDLE``,
  ``S-SEND-WAIT-HIT``, ``S-SEND-WAIT-MISS``, ``S-SEND-ACCEPT-REPLACE``.
  Sampled from the real rising-edge pre-snapshot and the independent model's
  handshake/history classification through :func:`sample_send_event`.
* ``COV-HISTORY`` / ``FC-HISTORY`` / ``CK-HISTORY`` -- scenarios
  ``S-HIST-EMPTY-REPEAT``, ``S-HIST-ROTATION-FILTER``, ``S-HIST-EVICT-SAME-EDGE``,
  ``S-HIST-HIT-NO-REFRESH``, ``S-HIST-FLUSH-WAIT``, ``S-HIST-FLUSH-HANDSHAKE``,
  ``S-HIST-FLUSH-MULTI``, ``S-HIST-FLUSH-RECOVERY``, ``S-HIST-RESET-ASYNC``.
  Sampled from the real probe/edge observations and the independent rotation
  history model through :func:`sample_history_event`.
* ``COV-MODE`` / ``FC-MODE`` / ``CK-MODE`` -- scenarios
  ``S-MODE-COMB-MATRIX``, ``S-MODE-NONZERO-PATTERN``,
  ``S-MODE-REALTIME-CHANGE``, ``S-MODE-NO-GATE`` and
  ``S-MODE-NO-INVALIDATE-ON-CHANGE``.  Sampled from the same real pre-edge
  pin snapshot and independent comparison path as the other groups through
  :func:`sample_mode_event` (gate ``out_valid=1``).

``FC-ENV`` / ``CK-ENV`` remain open (``OPEN-ENV-01``) and deliberately have no
formal coverage bins or expected hits.

All formal groups use the default task goal (100%) and ``capture=True``.  No
sampling has been executed by this module at import time; actual hits are
recorded only when the environment/cases drive the real DUT.
"""

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Iff,
)

MAX_VPN = (1 << 38) - 1

SEND_COVERAGE = CoverGroupDef(
    "COV-SEND",
    (
        CoverPointDef(
            "event",
            {
                "input_edge": Bin.values("input_edge"),
                "wait_edge": Bin.values("wait_edge"),
                "accept_edge": Bin.values("accept_edge"),
            },
            goal=100.0,
            description=(
                "[CK-SEND] 上升沿前真实快照分类的有效输入沿/有效未就绪等待沿/"
                "有效且就绪接受沿；排除复位与同步失效"
            ),
        ),
        CoverPointDef(
            "input_vpn",
            {
                "zero": Bin.values(0),
                "seven": Bin.values(7),
                "max": Bin.values(MAX_VPN),
                "normal": Bin.range(8, MAX_VPN - 1),
            },
            iff=Iff.equals("input_valid", True),
            goal=100.0,
            description=(
                "[CK-SEND] 有效输入沿真实 io_in_bits_vpn 取值分箱：0、7、"
                "最大 38 位 VPN 与普通非零值"
            ),
        ),
        CoverPointDef(
            "wait_relation",
            {
                "no_input": Bin.values("no_input"),
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            iff=Iff.equals("event", "wait_edge"),
            goal=100.0,
            description=(
                "[CK-SEND] 等待沿（io_out_valid=1 且 io_out_ready=0）下输入与"
                "沿前有效历史的关系：无输入/命中/未命中；来自真实快照与独立历史模型"
            ),
        ),
        CoverPointDef(
            "load_kind",
            {
                "empty_load": Bin.values("empty_load"),
                "same_edge_replace": Bin.values("same_edge_replace"),
            },
            iff=Iff.equals("has_load_kind", True),
            goal=100.0,
            description=(
                "[CK-SEND] 空待发位置装载与握手同沿替换的真实沿后有效位/地址观察"
            ),
        ),
    ),
    (
        CrossDef(
            "wait_edge_x_input",
            ("event", "wait_relation"),
            include=(
                ("wait_edge", "no_input"),
                ("wait_edge", "hit"),
                ("wait_edge", "miss"),
            ),
            description="[CK-SEND] 等待沿 × 无输入/命中/未命中 三交叉",
        ),
    ),
    iff=Iff.equals("valid_cycle", True),
    goal=100.0,
    description=(
        "COV-SEND / FC-SEND / CK-SEND：入口有效沿、等待沿、接受沿、边界 VPN、"
        "空装载与同沿替换及等待输入交叉；由监视器在真实沿前快照与独立模型分类的"
        "同一消费路径调用 sample_send_event。"
    ),
)

HISTORY_COVERAGE = CoverGroupDef(
    "COV-HISTORY",
    (
        CoverPointDef(
            "handshake_ordinal",
            {
                "first": Bin.values(1),
                "fifth": Bin.values(5),
            },
            iff=Iff.equals("is_handshake", True),
            goal=100.0,
            description=(
                "[CK-HISTORY] 目标握手沿按独立轮转历史模型记录的实际握手序号："
                "清空后首次与第五次"
            ),
        ),
        CoverPointDef(
            "special_event",
            {
                "same_edge_repeat": Bin.values("same_edge_repeat"),
                "evict_pre_compare_hit": Bin.values("evict_pre_compare_hit"),
                "filter_without_handshake": Bin.values("filter_without_handshake"),
                "flush_resend": Bin.values("flush_resend"),
            },
            iff=Iff.equals("has_special_event", True),
            goal=100.0,
            description=(
                "[CK-HISTORY] 同拍重复、淘汰前命中、无握手过滤与失效后重发等"
                "历史边界事件；来自真实重送探测结果与独立历史模型"
            ),
        ),
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values("sfence"),
                "satp_changed": Bin.values("satp_changed"),
                "vsatp_changed": Bin.values("vsatp_changed"),
                "hgatp_changed": Bin.values("hgatp_changed"),
                "priv_virt_changed": Bin.values("priv_virt_changed"),
                "multi": Bin.values("multi"),
            },
            iff=Iff.equals("is_flush", True),
            goal=100.0,
            description=(
                "[CK-HISTORY] 同步失效沿的五种单源与多源并发分类；复位不并入此箱，"
                "来源为真实失效引脚快照"
            ),
        ),
        CoverPointDef(
            "flush_phase",
            {
                "wait": Bin.values("wait"),
                "handshake": Bin.values("handshake"),
            },
            iff=Iff.equals("is_flush", True),
            goal=100.0,
            description=(
                "[CK-HISTORY] 同步失效沿前的待发状态：等待（V=1,R=0）或"
                "握手（V=1,R=1）；来源为真实沿前快照"
            ),
        ),
        CoverPointDef(
            "reset_observation",
            {
                "async_clear": Bin.values("async_clear"),
                "priority": Bin.values("priority"),
                "no_replay": Bin.values("no_replay"),
                "resend": Bin.values("resend"),
            },
            iff=Iff.equals("is_reset_observation", True),
            goal=100.0,
            description=(
                "[CK-HISTORY] 异步复位单独观察：立即清有效位、复位优先、释放后"
                "无自动重放、复位后重发旧地址；不与同步失效箱混计"
            ),
        ),
    ),
    (
        CrossDef(
            "flush_source_x_phase",
            ("flush_source", "flush_phase"),
            description=(
                "[CK-HISTORY] 五种单源失效 × 等待/握手与多源并发 × 等待/握手交叉"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "COV-HISTORY / FC-HISTORY / CK-HISTORY：握手序号、历史边界事件、"
        "五源及多源失效 × 等待/握手、异步复位独立观察；由监视器/检查器在真实"
        "快照与独立历史模型同一消费路径调用 sample_history_event。"
    ),
)

MODE_COVERAGE = CoverGroupDef(
    "COV-MODE",
    (
        CoverPointDef(
            "priv_virt",
            {"disabled": Bin.values(0), "enabled": Bin.values(1)},
            goal=100.0,
            description="[CK-MODE] 请求有效时真实 io_csr_priv_virt 引脚取值",
        ),
        CoverPointDef(
            "vsatp_mode",
            {"zero": Bin.values(0), "nonzero": Bin.range(1, 15)},
            goal=100.0,
            description="[CK-MODE] 请求有效时真实 io_csr_vsatp_mode[3:0] 非零归约",
        ),
        CoverPointDef(
            "hgatp_mode",
            {"zero": Bin.values(0), "nonzero": Bin.range(1, 15)},
            goal=100.0,
            description="[CK-MODE] 请求有效时真实 io_csr_hgatp_mode[3:0] 非零归约",
        ),
        CoverPointDef(
            "out_ready",
            {"wait": Bin.values(0), "accept": Bin.values(1)},
            goal=100.0,
            description="[CK-MODE] 请求有效时真实 io_out_ready 的等待/接受相位",
        ),
    ),
    (
        CrossDef(
            "mode_x_ready",
            ("priv_virt", "vsatp_mode", "hgatp_mode", "out_ready"),
            description=(
                "[CK-MODE] 虚拟化使能 × VSATP 非零 × HGATP 非零 × 就绪两值"
                "共 16 个交叉"
            ),
        ),
    ),
    iff=Iff.equals("out_valid", True),
    goal=100.0,
    description=(
        "COV-MODE / FC-MODE / CK-MODE：请求有效时 8 种模式组合 × 等待/接受"
        "16 交叉；由监视器在真实沿前引脚快照与独立模型比较的同一消费路径调用"
        "sample_mode_event，out_valid=1 门控并忽略无效事务。"
    ),
)

send_coverage = SEND_COVERAGE.instantiate("L2TlbPrefetch.COV-SEND")
history_coverage = HISTORY_COVERAGE.instantiate("L2TlbPrefetch.COV-HISTORY")
mode_coverage = MODE_COVERAGE.instantiate("L2TlbPrefetch.COV-MODE")

FORMAL_COVERAGE_GROUPS = (send_coverage, history_coverage, mode_coverage)


def sample_send_event(
    *,
    event: str,
    valid_cycle: bool = True,
    input_valid: bool = False,
    input_vpn: int = 0,
    wait_relation: str = "no_input",
    load_kind: str = "empty_load",
    has_load_kind: bool = False,
):
    """Record one real COV-SEND observation.

    The caller (monitor/checker) supplies the actual pre-edge snapshot values and
    the independent model's classification; this helper only forwards them to
    the formal group.  ``event`` is one of ``input_edge``, ``wait_edge`` or
    ``accept_edge``.  ``wait_relation`` is ``no_input``/``hit``/``miss`` when
    ``event == "wait_edge"``.  ``load_kind`` is ``empty_load`` or
    ``same_edge_replace`` when ``has_load_kind`` is true.  Reset/flush cycles
    pass ``valid_cycle=False`` so they are gated out of COV-SEND.
    """
    return send_coverage.sample(
        {
            "valid_cycle": bool(valid_cycle),
            "event": event,
            "input_valid": bool(input_valid),
            "input_vpn": int(input_vpn),
            "wait_relation": wait_relation,
            "load_kind": load_kind,
            "has_load_kind": bool(has_load_kind),
        }
    )


def sample_history_event(
    *,
    is_handshake: bool = False,
    handshake_ordinal: int = 1,
    has_special_event: bool = False,
    special_event: str = "same_edge_repeat",
    is_flush: bool = False,
    flush_source: str = "sfence",
    flush_phase: str = "wait",
    is_reset_observation: bool = False,
    reset_observation: str = "async_clear",
):
    """Record one real COV-HISTORY observation.

    ``handshake_ordinal`` is the independent model's handshake count after the
    last reset/flush clear when ``is_handshake`` is true.  ``special_event`` is
    one of ``same_edge_repeat``, ``evict_pre_compare_hit``,
    ``filter_without_handshake`` or ``flush_resend`` when ``has_special_event``
    is true.  ``flush_source`` is ``sfence``/``satp_changed``/``vsatp_changed``/
    ``hgatp_changed``/``priv_virt_changed``/``multi`` and ``flush_phase`` is
    ``wait``/``handshake`` when ``is_flush`` is true.  ``reset_observation`` is
    ``async_clear``/``priority``/``no_replay``/``resend`` when
    ``is_reset_observation`` is true; reset is never folded into flush bins.
    """
    return history_coverage.sample(
        {
            "is_handshake": bool(is_handshake),
            "handshake_ordinal": int(handshake_ordinal),
            "has_special_event": bool(has_special_event),
            "special_event": special_event,
            "is_flush": bool(is_flush),
            "flush_source": flush_source,
            "flush_phase": flush_phase,
            "is_reset_observation": bool(is_reset_observation),
            "reset_observation": reset_observation,
        }
    )


def sample_mode_event(
    *,
    priv_virt: int,
    vsatp_mode: int,
    hgatp_mode: int,
    out_ready: int,
    out_valid: int,
):
    """Record one real COV-MODE observation from the pre-edge pin snapshot.

    The caller (monitor/checker) supplies the actual values decoded from the
    same pre-edge pin snapshot used for comparison.  The group-level gate
    ``out_valid == 1`` keeps only cycles with a valid pending request and
    ignores invalid transactions, including reset cycles.
    """
    return mode_coverage.sample(
        {
            "priv_virt": int(priv_virt),
            "vsatp_mode": int(vsatp_mode),
            "hgatp_mode": int(hgatp_mode),
            "out_ready": int(out_ready),
            "out_valid": int(out_valid),
        }
    )
