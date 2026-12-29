"""Capture and decode every related channel from the same simulation phase."""

from dataclasses import fields

from suites.cache.l2.testbenches.txrsp.transactions import Edge, MshrPayload, PipePayload, PipeStatus, Response


class TxrspMonitor:
    def __init__(self, bundle):
        self._read = bundle.read

    def capture(self, drive, *, cycle, native_tick, epoch, phase):
        read = self._read

        def payload(channel, payload_type):
            return payload_type(**{
                field.name: read(f"{channel}_bits_{field.name}")
                for field in fields(payload_type)
            })

        pipe_valid = bool(read("io_pipeRsp_valid"))
        pipe = payload("io_pipeRsp", PipePayload)
        mshr_valid = bool(read("io_mshrRsp_valid"))
        mshr = payload("io_mshrRsp", MshrPayload)
        status = tuple(
            PipeStatus(read(f"{name}_valid"), read(f"{name}_bits_channel"),
                       read(f"{name}_bits_txChannel"), read(f"{name}_bits_mshrTask"))
            for name in (f"io_pipeStatusVec_{index}" for index in range(1, 5))
        )
        edge = Edge(
            cycle=cycle, native_tick=native_tick, epoch=epoch, phase=phase,
            reset=bool(read("reset")),
            pipe_valid=pipe_valid, pipe_payload=pipe,
            pipe_uid=drive.pipe.uid if pipe_valid and drive.pipe is not None else None,
            mshr_valid=mshr_valid, mshr_payload=mshr,
            mshr_uid=drive.mshr.uid if mshr_valid and drive.mshr is not None else None,
            mshr_ready=bool(read("io_mshrRsp_ready")), out_valid=bool(read("io_out_valid")),
            out_ready=bool(read("io_out_ready")), out_payload=payload("io_out", Response),
            status=status, block_mshr=bool(read("io_toReqArb_blockMSHRReqEntrance")),
            block_sink_b=bool(read("io_toReqArb_blockSinkBReqEntrance")),
        )
        for source, valid, actual in (("Pipe", pipe_valid, pipe), ("MSHR", mshr_valid, mshr)):
            lane = source.lower()
            offered = getattr(drive, lane)
            expected = offered.payload if offered is not None else getattr(drive, f"invalid_{lane}_payload")
            if valid != (offered is not None) or (expected is not None and actual != expected):
                raise AssertionError(f"{source} drive differs from {phase} snapshot at cycle {cycle}")
        if (edge.reset, edge.out_ready, status) != (drive.reset, drive.out_ready, drive.status):
            raise AssertionError(f"control drive differs from {phase} snapshot at cycle {cycle}")
        return edge
