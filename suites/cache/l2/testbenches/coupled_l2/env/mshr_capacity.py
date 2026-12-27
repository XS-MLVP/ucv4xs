"""Sample the accepted slice-0 admissions, backpressure and live MSHR slots."""

from ..transactions import MshrCapacitySample


class MshrCapacityMonitor:
    def __init__(self, replay):
        self.replay = replay
        self.samples = []
        controller = "slices_0.mshrCtl."
        self.pressure = replay.internal(tuple(controller + "io_" + name for name in (
            "pipeStatusVec_0_valid", "pipeStatusVec_1_valid",
            "toReqArb_blockA_s1", "toReqArb_blockB_s1",
            "toMainPipe_mshr_alloc_ptr", "fromMainPipe_mshr_alloc_s3_valid",
        )))
        self.slots = tuple(replay.internal(tuple(
            controller + f"io_msInfo_{index}_" + field for field in (
                "valid", "bits_channel", "bits_set", "bits_reqTag", "bits_willFree",
                "bits_w_grantfirst", "bits_w_grantlast",
            )
        )) for index in range(16))
        self.allocation = replay.internal(tuple(
            controller + f"io_fromMainPipe_mshr_alloc_s3_bits_task_{field}"
            for field in ("channel", "set", "tag")
        ))
        self.admissions = tuple(replay.internal(tuple(
            f"slices_0.reqArb.io_sink{kind}_{field}"
            for field in ("valid", "ready", "bits_set", "bits_tag", "bits_" + identity)
        )) for kind, identity in (("A", "sourceId"), ("B", "txnID")))

    def observe(self, edge):
        pipe0, pipe1, block_a, block_b, pointer, allocating = self.replay.sample(self.pressure)
        live = []
        for index, pins in enumerate(self.slots):
            valid, *fields = self.replay.sample(pins)
            if valid:
                live.append((index, *fields))
        accepted_a, accepted_b = (self._accepted(pins) for pins in self.admissions)
        allocation = (pointer, *self.replay.sample(self.allocation)) if allocating else None
        self.samples.append(MshrCapacitySample(
            edge, (pipe0, pipe1), (block_a, block_b), tuple(live),
            allocation, accepted_a, accepted_b,
        ))

    def _accepted(self, pins):
        valid, ready, *identity = self.replay.sample(pins)
        return tuple(identity) if valid and ready else None


VECTORS = {
    14: (
        "ed23a210b150fd30cefa82b67a8b41a94c0564dbdf2d44a342a73eafcd176866",
        "110e5cffa4d516e69b28bfea67d7e797c08d080a213a6cc3b0b9888c719bd04a",
        "9f9c82d297cb83e640f36a16d05ea74238947491c8973abe3fd086ae005b5a37",
    ),
    15: (
        "5f4b57dba9a3a97a141042843e1c9aeba25a9d41f5e1f5539c32b57ed1410a28",
        "dfb87e2836a1fe347139546e3b907d48d7e74231aeac289a8debf9d991af98ab",
        "c0986cd80524cee6d2a0e6e0e996991ae60c1af889391de4cf064f582c4ff055",
    ),
}
