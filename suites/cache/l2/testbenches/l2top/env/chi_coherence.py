"""Collect accepted snoops and nested MSHR transitions on the parent DUT."""

from .cache_stream import CacheStreamMonitor, SnoopBurstMonitor, _registered_pins


class NestedCmoMonitor(CacheStreamMonitor):
    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        base = "L2TopDut_top.L2Top.inner_l2cache.slices_0."
        self.rx = _registered_pins(dut, base + "rxsnp.", (
            "io_rxsnp_valid", "io_rxsnp_ready", "io_rxsnp_bits_txnID",
            "io_rxsnp_bits_addr", "queue.io_deq_valid", "io_task_valid",
            "io_task_ready", "io_task_bits_snpHitRelease",
            "io_task_bits_snpHitReleaseIdx", "io_task_bits_snpHitReleaseToInval",
            "io_task_bits_snpHitReleaseToClean", "io_task_bits_snpHitReleaseWithData",
            "io_task_bits_snpHitReleaseMeta_state", "io_task_bits_snpHitReleaseMeta_dirty",
        ))
        self.ms = _registered_pins(dut, base + "mshrCtl.", (
            *(f"io_msInfo_{i}_valid" for i in range(16)),
            *(f"io_msInfo_0_bits_{key}" for key in (
                "set", "reqTag", "metaTag", "meta_state", "meta_dirty", "dirHit",
                "s_release", "w_rprobeacklast", "w_releaseack",
            )),
            "io_nestedwb_b_toClean", "io_nestedwb_b_toN", "io_nestedwb_b_inv_dirty",
        ))
        self.arb = _registered_pins(dut, base + "reqArb.io_taskToPipe_s2_", (
            "valid", "bits_channel", "bits_mshrTask", "bits_txnID", "bits_set", "bits_tag",
        ))
        self.nested = {}

    def sample(self, edge, read):
        super().sample(edge, read)
        if 1096 <= edge <= 1104:
            self.nested[edge] = {
                "rx": {name: int(pin.value) for name, pin in self.rx.items()},
                "ms": {name: int(pin.value) for name, pin in self.ms.items()},
                "arb": {name: int(pin.value) for name, pin in self.arb.items()},
            }


class SnoopCreditMonitor(CacheStreamMonitor):
    fields = (
        "lcreditPool", "lcreditInflight", "queue.io_count", "io_in_flitv", "accept",
        "lcreditOut", "io_in_lcrdv", "io_out_valid", "io_out_ready", "io_state_state",
    )

    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        self.rx = _registered_pins(
            dut, "L2TopDut_top.L2Top.inner_l2cache.linkMonitor.LCredit2Decoupled_rxsnp.",
            self.fields,
        )
        self.snoop_credit = []

    def sample(self, edge, read):
        super().sample(edge, read)
        if edge >= 1050:
            self.snoop_credit.append((edge, tuple(int(self.rx[name].value) for name in self.fields)))


class CleanSnoopMonitor(SnoopBurstMonitor):
    """Record TXDAT consumption and replenishment along with B/C handshakes."""

    def __init__(self, dut):
        super().__init__(dut)
        self.dat_credits = []

    def sample(self, edge, read):
        prefix = "io_chi_tx_dat_"
        consume = read(prefix + "flitv")
        grant = read(prefix + "lcrdv")
        if consume or grant:
            self.dat_credits.append((edge, consume, grant))
        super().sample(edge, read)


class StashFirstRequestMonitor(CacheStreamMonitor):
    """Capture one Stash entry and the complete public CHI credit history."""

    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        prefix = "L2TopDut_top.L2Top.inner_l2cache.prefetcher.stashPrefetcher."
        self.states = _registered_pins(
            dut, prefix, tuple(f"stashPrefetchEntries_{i}.state" for i in range(16)),
        )
        self.history = {}

    def sample(self, edge, read):
        super().sample(edge, read)
        if edge >= 1060:
            self.history[edge] = tuple(int(pin.value) for pin in self.states.values())


class MshrCapacityMonitor(SnoopBurstMonitor):
    """Observe admission, pipeline accounting and per-slot identity on slice 0."""

    slot_fields = ("channel", "set", "reqTag", "reqTimer", "willFree", "dirHit",
                   "w_grantfirst", "w_grantlast")
    admission_fields = {"A": ("set", "tag", "opcode", "sourceId"),
                        "B": ("set", "tag", "chiOpcode", "txnID")}

    def __init__(self, dut):
        super().__init__(dut)
        base = "L2TopDut_top.L2Top.inner_l2cache.slices_0."
        self.ms = _registered_pins(dut, base + "mshrCtl.", (
            "io_toReqArb_blockA_s1", "io_toReqArb_blockB_s1",
            "io_pipeStatusVec_0_valid", "io_pipeStatusVec_1_valid",
            "io_fromMainPipe_mshr_alloc_s3_valid",
            *(f"io_fromMainPipe_mshr_alloc_s3_bits_task_{field}"
              for field in ("set", "tag", "opcode", "sourceId", "channel", "chiOpcode", "txnID")),
            *(f"io_msInfo_{slot}_valid" for slot in range(16)),
            *(f"io_msInfo_{slot}_bits_{field}" for slot in range(16) for field in self.slot_fields),
        ))
        self.arb = _registered_pins(dut, base + "reqArb.", tuple(
            f"io_sink{lane}_{field}" for lane, fields in self.admission_fields.items()
            for field in ("valid", "ready", *(f"bits_{field}" for field in fields))
        ))
        self.history = {}

    def sample(self, edge, read):
        super().sample(edge, read)
        if edge < 1060:
            return

        def ms(name):
            return int(self.ms[name].value)

        def arb(name):
            return int(self.arb[name].value)

        admissions = {}
        for lane, fields in self.admission_fields.items():
            prefix = f"io_sink{lane}_"
            if arb(prefix + "valid") and arb(prefix + "ready"):
                admissions[lane] = tuple(arb(prefix + "bits_" + field) for field in fields)
        slots = {
            slot: tuple(ms(f"io_msInfo_{slot}_bits_{field}") for field in self.slot_fields)
            for slot in range(16) if ms(f"io_msInfo_{slot}_valid")
        }
        allocation = None
        if ms("io_fromMainPipe_mshr_alloc_s3_valid"):
            allocation = tuple(ms("io_fromMainPipe_mshr_alloc_s3_bits_task_" + field)
                               for field in ("set", "tag", "opcode", "sourceId", "channel", "chiOpcode", "txnID"))
        self.history[edge] = (
            admissions, slots, allocation,
            (ms("io_pipeStatusVec_0_valid"), ms("io_pipeStatusVec_1_valid")),
            (ms("io_toReqArb_blockA_s1"), ms("io_toReqArb_blockB_s1")),
        )


class ReplacementVictimMonitor(CacheStreamMonitor):
    """Capture the snoop queue and allocated victim during replacement."""

    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        base = "L2TopDut_top.L2Top.inner_l2cache.slices_0."
        self.rx = _registered_pins(dut, base + "rxsnp.", (
            "io_rxsnp_valid", "io_rxsnp_ready", "io_rxsnp_bits_txnID", "io_rxsnp_bits_addr",
            "queue.io_deq_valid", "io_task_valid", "io_task_ready",
            "io_task_bits_snpHitRelease", "io_task_bits_snpHitReleaseIdx",
            "io_task_bits_snpHitReleaseToInval", "io_task_bits_snpHitReleaseToClean",
            "io_task_bits_snpHitReleaseWithData", "replaceBlockSnpMask_REG",
        ))
        self.ms = _registered_pins(dut, base + "mshrCtl.", (
            "io_msInfo_0_valid", "io_nestedwb_b_inv_dirty",
            *(f"io_msInfo_0_bits_{field}" for field in (
                "set", "reqTag", "metaTag", "meta_state", "dirHit", "s_cmoresp",
                "w_replResp", "w_rprobeacklast", "w_releaseack", "willFree",
            )),
        ))
        self.history = {}

    def sample(self, edge, read):
        super().sample(edge, read)
        if 1327 <= edge <= 1336:
            self.history[edge] = (
                {name: int(pin.value) for name, pin in self.rx.items()},
                {name: int(pin.value) for name, pin in self.ms.items()},
            )
