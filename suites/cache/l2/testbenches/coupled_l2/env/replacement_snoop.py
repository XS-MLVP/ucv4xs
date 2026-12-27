"""Capture a snoop alongside a dirty victim and its MSHR retirement."""

class ReplacementSnoopMonitor:
    def __init__(self, replay):
        self.replay = replay
        self.received = []
        self.tasks = []
        self.captures = []
        self.window = {}
        rx = "slices_0.rxsnp."
        mshr = "slices_0.mshrCtl."
        arb = "slices_0.reqArb."
        self.ingress = replay.internal(tuple(rx + "io_rxsnp_" + name for name in (
            "valid", "ready", "bits_srcID", "bits_txnID", "bits_opcode",
            "bits_addr", "bits_doNotGoToSD", "bits_retToSrc",
        )))
        self.task = replay.internal(tuple(rx + "io_task_" + name for name in (
            "valid", "ready", "bits_set", "bits_tag", "bits_txnID", "bits_chiOpcode",
            "bits_snpHitRelease", "bits_snpHitReleaseToInval", "bits_snpHitReleaseToClean",
            "bits_snpHitReleaseWithData", "bits_snpHitReleaseIdx",
        )))
        self.arb = replay.internal(tuple(arb + "io_taskToPipe_s2_" + name for name in (
            "valid", "bits_txnID", "bits_mshrTask", "bits_channel", "bits_set",
            "bits_tag", "bits_chiOpcode",
        )))
        self.victim_fields = (
            "set", "reqTag", "metaTag", "meta_state", "meta_dirty", "dirHit", "s_cmoresp",
            "w_rprobeacklast", "willFree", "w_replResp", "w_releaseack",
        )
        self.victim = replay.internal(tuple(mshr + "io_msInfo_0_bits_" + name
                                           for name in self.victim_fields))
        self.live = replay.internal(tuple(mshr + f"io_msInfo_{index}_valid" for index in range(16)))
        self.block_inputs = replay.internal((rx + "queue.io_deq_valid",
                                             mshr + "io_nestedwb_b_inv_dirty"))

    def observe(self, edge):
        valid, ready, *snoop = self.replay.sample(self.ingress)
        if valid and ready:
            self.received.append((edge, *snoop))
        task_valid, task_ready, *task = self.replay.sample(self.task)
        if task_valid:
            self.tasks.append((edge, task_ready, *task))
        valid, txn_id, mshr_task, *pipe = self.replay.sample(self.arb)
        if valid and txn_id == 0x633 and not mshr_task:
            self.captures.append((edge, *pipe))

        if 1328 <= edge <= 1336:
            queued, invalidate_dirty = self.replay.sample(self.block_inputs)
            self.window[edge] = {
                **dict(zip(self.victim_fields, self.replay.sample(self.victim), strict=True)),
                "live": self.replay.sample(self.live),
                "queued": queued,
                "invalidate_dirty": invalidate_dirty,
                "valid": task_valid,
                "ready": task_ready,
            }

    def terminal_slots(self):
        return tuple(index for index, valid in enumerate(self.replay.sample(self.live)) if valid)
