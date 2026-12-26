"""Functional coverage model for L2TlbMissQueue.

Groups, bins and crosses implement the coverage goals in
docs/spec/design/L2TlbMissQueue.md (COV-DATA, COV-LIMIT, COV-CLEAR) and their
checkpoints CK-HOLD, CK-DATA, CK-LIMIT and CK-CLEAR.

Sampling is transaction/cycle based and is driven by the environment monitor
from pre-edge port snapshots and independent reference-queue events:

* sample_delivery(vpn=..., is_llptw=..., was_blocked=...) on a normal D event
  (io_out_valid && io_out_ready with no clear/reset active on that edge).
* sample_cycle(n=..., in_valid=..., in_ready=..., out_valid=..., out_ready=...,
  accepted=..., delivered=..., reset_active=..., flush_sources=...) on every
  rising-edge pre-snapshot, where n is the independent reference occupancy
  before the edge and flush_sources maps the five invalidate ports to values.
* sample_async_reset() when the monitor observes the asynchronous reset taking
  effect between two clock edges.

No environment wiring or DUT sampling is claimed by this definition alone.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

COV_DATA_ID = "COV-DATA"
COV_LIMIT_ID = "COV-LIMIT"
COV_CLEAR_ID = "COV-CLEAR"

VPN_WIDTH = 38
VPN_ALL_ONES = (1 << VPN_WIDTH) - 1
QUEUE_DEPTH = 40

FLUSH_PORTS = (
    ("sfence", "io_sfence_valid"),
    ("satp", "io_csr_satp_changed"),
    ("vsatp", "io_csr_vsatp_changed"),
    ("hgatp", "io_csr_hgatp_changed"),
    ("priv_virt", "io_csr_priv_virtChanged"),
)

COV_DATA = CoverGroupDef(
    COV_DATA_ID,
    (
        CoverPointDef(
            "vpn_extreme",
            {
                "zero": Bin.values("zero"),
                "ones": Bin.values("ones"),
                "other": Bin.ignore(Bin.values("other")),
            },
            goal=100.0,
            description="[CK-DATA] 正常交付 D 时页号全零/全一（其余页号忽略）",
        ),
        CoverPointDef(
            "is_llptw",
            {
                "clear": Bin.values(0),
                "set": Bin.values(1),
            },
            goal=100.0,
            description="[CK-DATA] 正常交付 D 时低层遍历标志两值",
        ),
        CoverPointDef(
            "was_blocked",
            {
                "not_blocked": Bin.values(0),
                "blocked": Bin.values(1),
            },
            goal=100.0,
            description="[CK-DATA] 交付条目在队首期间曾被出口背压阻塞",
        ),
    ),
    (
        CrossDef(
            "is_llptw_x_blocked",
            ("is_llptw", "was_blocked"),
            include=(
                ("clear", "not_blocked"),
                ("clear", "blocked"),
                ("set", "not_blocked"),
                ("set", "blocked"),
            ),
            description="[CK-DATA] 低层遍历标志 × 曾被阻塞交叉",
        ),
    ),
    goal=100.0,
    description=(
        "COV-DATA (FC-ORDER, CK-DATA): 正常 D 时页号全零/全一、低层标志两值及"
        "低层标志×曾被阻塞交叉；忽略取消项；以 CK-DATA 比对通过为有效性保护。"
    ),
)

COV_LIMIT = CoverGroupDef(
    COV_LIMIT_ID,
    (
        CoverPointDef(
            "occupancy",
            {
                "n0": Bin.values("n0"),
                "n1": Bin.values("n1"),
                "n39": Bin.values("n39"),
                "n40": Bin.values("n40"),
                "other": Bin.ignore(Bin.values("other")),
            },
            goal=100.0,
            description="[CK-LIMIT] 非清空沿前参考占用 N=0/1/39/40 边界采样",
        ),
        CoverPointDef(
            "accept_wrap",
            {
                "crossed_40": Bin.values(1),
                "not_crossed": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-LIMIT] 累计接受次数跨越 40 的回绕轨迹",
        ),
        CoverPointDef(
            "full_wait",
            {
                "waiting": Bin.values(1),
                "not_waiting": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description=(
                "[CK-HOLD, CK-LIMIT] 沿前满且入口有效未就绪形成满等待对"
                "（等待不要求入口握手 A）"
            ),
        ),
        CoverPointDef(
            "target_ready",
            {
                "not_ready": Bin.values(0),
                "ready": Bin.values(1),
            },
            goal=100.0,
            description="[CK-LIMIT] 采样沿前目标 io_out_ready 两值",
        ),
        CoverPointDef(
            "dual_transfer",
            {
                "dual": Bin.values(1),
                "single_or_idle": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-LIMIT] 中间占用同拍 A 与 D 完成一进一出",
        ),
    ),
    (
        CrossDef(
            "full_wait_x_target_ready",
            ("full_wait", "target_ready"),
            include=(
                ("waiting", "not_ready"),
                ("waiting", "ready"),
            ),
            description="[CK-LIMIT] 满等待 × 目标就绪两值交叉",
        ),
    ),
    goal=100.0,
    description=(
        "COV-LIMIT (FC-ORDER, CK-LIMIT): 排除清空沿后采样 N=0/1/39/40、累计接受"
        "跨 40 回绕、满等待×目标就绪交叉及中间占用双传输；以输入保持检查和容量"
        "比对通过为有效性保护，满等待不要求 A。"
    ),
)

COV_CLEAR = CoverGroupDef(
    COV_CLEAR_ID,
    (
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values("sfence"),
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "priv_virt": Bin.values("priv_virt"),
                "multi": Bin.values("multi"),
                "none": Bin.ignore(Bin.values("none")),
            },
            goal=100.0,
            description="[CK-CLEAR] 同步冲刷源分类：五源单独与多源同时",
        ),
        CoverPointDef(
            "consecutive_flush",
            {
                "consecutive": Bin.values(1),
                "single_edge": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-CLEAR] 冲刷源连续多拍保持高形成连续冲刷",
        ),
        CoverPointDef(
            "async_reset",
            {
                "asserted": Bin.values(1),
                "none": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-CLEAR] 两沿间异步复位生效（不要求 D）",
        ),
        CoverPointDef(
            "reset_overlap",
            {
                "overlap": Bin.values(1),
                "none": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-CLEAR] 同一上升沿复位与冲刷重合事件（复位优先）",
        ),
        CoverPointDef(
            "sync_flush",
            {
                "flush": Bin.values(1),
                "none": Bin.ignore(Bin.values(0)),
            },
            goal=100.0,
            description="[CK-CLEAR] 上升沿采样到同步冲刷且 reset=0",
        ),
        CoverPointDef(
            "flush_occupancy",
            {
                "empty": Bin.values("empty"),
                "partial_dual": Bin.values("partial_dual"),
                "full": Bin.values("full"),
                "other": Bin.ignore(Bin.values("other")),
            },
            goal=100.0,
            description="[CK-CLEAR] 同步冲刷沿前占用：空/部分占用双传输/满",
        ),
    ),
    (
        CrossDef(
            "sync_flush_x_occupancy",
            ("sync_flush", "flush_occupancy"),
            include=(
                ("flush", "empty"),
                ("flush", "partial_dual"),
                ("flush", "full"),
            ),
            description="[CK-CLEAR] 同步冲刷 × 空/部分占用双传输/满交叉",
        ),
    ),
    goal=100.0,
    description=(
        "COV-CLEAR (FC-CLEAR, CK-CLEAR): 五源单独、多源、连续冲刷、异步复位、"
        "复位与冲刷重合并交叉同步冲刷×空/部分占用双传输/满；以 CK-CLEAR 核对"
        "清空及首个新项为有效性保护。"
    ),
)


class L2TlbMissQueueCoverage:
    """Instantiated formal groups plus the declared sampling entry points."""

    def __init__(self, *, capture: bool = True):
        self.cov_data = COV_DATA.instantiate(COV_DATA_ID, capture=capture)
        self.cov_limit = COV_LIMIT.instantiate(COV_LIMIT_ID, capture=capture)
        self.cov_clear = COV_CLEAR.instantiate(COV_CLEAR_ID, capture=capture)
        self._accept_total = 0
        self._prev_sync_flush = False

    @property
    def groups(self):
        return (self.cov_data, self.cov_limit, self.cov_clear)

    @staticmethod
    def classify_flush_sources(flush_sources):
        active = {
            label
            for label, port in FLUSH_PORTS
            if flush_sources.get(port, 0)
        }
        if not active:
            return "none"
        if len(active) == 1:
            return next(iter(active))
        return "multi"

    @staticmethod
    def classify_occupancy(n):
        if n == 0:
            return "n0"
        if n == 1:
            return "n1"
        if n == QUEUE_DEPTH - 1:
            return "n39"
        if n == QUEUE_DEPTH:
            return "n40"
        return "other"

    def sample_delivery(self, *, vpn, is_llptw, was_blocked):
        if vpn == 0:
            vpn_extreme = "zero"
        elif vpn == VPN_ALL_ONES:
            vpn_extreme = "ones"
        else:
            vpn_extreme = "other"
        self.cov_data.sample(
            {
                "vpn_extreme": vpn_extreme,
                "is_llptw": 1 if is_llptw else 0,
                "was_blocked": 1 if was_blocked else 0,
            }
        )

    def sample_cycle(
        self,
        *,
        n,
        in_valid,
        in_ready,
        out_valid,
        out_ready,
        accepted,
        delivered,
        reset_active,
        flush_sources,
    ):
        flush_active = any(flush_sources.get(port, 0) for _, port in FLUSH_PORTS)
        sync_flush = (not reset_active) and flush_active
        overlap = bool(reset_active) and flush_active

        if not reset_active and not sync_flush:
            if accepted:
                self._accept_total += 1
            crossed = self._accept_total == QUEUE_DEPTH + 1
            self.cov_limit.sample(
                {
                    "occupancy": self.classify_occupancy(n),
                    "accept_wrap": 1 if crossed else 0,
                    "full_wait": 1
                    if (n == QUEUE_DEPTH and in_valid and not in_ready)
                    else 0,
                    "target_ready": 1 if out_ready else 0,
                    "dual_transfer": 1 if (accepted and delivered) else 0,
                }
            )

        if sync_flush:
            if n == 0:
                occupancy_class = "empty"
            elif n == QUEUE_DEPTH:
                occupancy_class = "full"
            elif accepted and delivered:
                occupancy_class = "partial_dual"
            else:
                occupancy_class = "other"
            self.cov_clear.sample(
                {
                    "flush_source": self.classify_flush_sources(flush_sources),
                    "consecutive_flush": 1 if self._prev_sync_flush else 0,
                    "async_reset": 0,
                    "reset_overlap": 0,
                    "sync_flush": 1,
                    "flush_occupancy": occupancy_class,
                }
            )
        elif overlap:
            self.cov_clear.sample(
                {
                    "flush_source": "none",
                    "consecutive_flush": 0,
                    "async_reset": 0,
                    "reset_overlap": 1,
                    "sync_flush": 0,
                    "flush_occupancy": "other",
                }
            )

        self._prev_sync_flush = sync_flush

    def sample_async_reset(self):
        self._prev_sync_flush = False
        self.cov_clear.sample(
            {
                "flush_source": "none",
                "consecutive_flush": 0,
                "async_reset": 1,
                "reset_overlap": 0,
                "sync_flush": 0,
                "flush_occupancy": "other",
            }
        )


def instantiate_coverage(*, capture: bool = True):
    return L2TlbMissQueueCoverage(capture=capture)
