from toffee import ClockCycles, CombStable, Execution, FallingEdge, RisingEdge, XCommClockBackend

from .bundle import (
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    bind_dut,
    bind_inputs,
    bind_outputs,
)
from suites.memblock.dcache.testbenches.duplicated_tag_array.coverage.ucagent import (
    sample_conflict,
    sample_mbist,
    sample_read,
    sample_reset,
    sample_write,
)
from suites.memblock.dcache.testbenches.duplicated_tag_array.transactions.ucagent import (
    ConflictResult,
    MbistRequest,
    MbistResult,
    ReadRequest,
    ReadResult,
    WriteRequest,
    WriteResult,
)


class DuplicatedTagArrayEnv:
    def __init__(self, dut, coverage=None, ut_check=None):
        self.dut = dut
        self.coverage = coverage
        self.check = ut_check
        self.inputs, self.outputs = bind_dut(dut)
        self.input_names = INPUT_PORT_NAMES
        self.output_names = OUTPUT_PORT_NAMES
        for pin in self.inputs.values():
            pin.AsImmWrite()
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self._defaults = {name: 0 for name in INPUT_PORT_NAMES}
        self._outstanding = 0
        self._aligned = False

    def close(self):
        self.backend.close()

    def finish(self):
        if self._outstanding:
            raise RuntimeError(f"{self._outstanding} outstanding transactions")
        return True

    def _drive(self, overrides):
        state = dict(self._defaults)
        state.update(overrides)
        self.inputs.drive(state)

    async def _cycle(self, **overrides):
        await FallingEdge(self.dut.clock)
        self._drive(overrides)
        await RisingEdge(self.dut.clock)
        await CombStable()
        return self.outputs.sample()

    async def run_cycles(self, cycles):
        snapshots = []
        if not self._aligned:
            await RisingEdge(self.dut.clock)
            self._aligned = True
        for overrides in cycles:
            self._drive(overrides)
            await ClockCycles(self.dut.clock, 1)
            await CombStable()
            snapshots.append(self.outputs.sample())
        return snapshots

    async def reset(self, hold_cycles=2, sweep_cycles=256):
        cycles = [{"reset": 1} for _ in range(hold_cycles)]
        cycles.extend({"reset": 0} for _ in range(sweep_cycles))
        snapshots = await self.run_cycles(cycles)
        return snapshots[-1]

    async def reset_with_probe(self, probe_cycles=8, probe_port=3, probe_idx=0, sweep_cycles=256):
        cycles = [{"reset": 1}, {"reset": 1}]
        probe = {
            "reset": 0,
            f"io_read_{probe_port}_valid": 1,
            f"io_read_{probe_port}_bits_idx": probe_idx,
        }
        cycles.extend(dict(probe) for _ in range(probe_cycles))
        cycles.extend({"reset": 0} for _ in range(sweep_cycles - probe_cycles))
        snapshots = await self.run_cycles(cycles)
        if probe_cycles:
            sample_reset(0, snapshots[2]["io_read_3_ready"].as_int())
        sample_reset(1, snapshots[-1]["io_read_3_ready"].as_int())
        return snapshots

    def _make_read_result(self, request, snapshot, accepted):
        ready = snapshot["io_read_3_ready"].as_int()
        return ReadResult(
            request=request,
            offered=True,
            accepted=accepted,
            ready=ready,
            words=tuple(response_words(snapshot, request.port)),
            snapshot=snapshot,
            completed=accepted,
        )

    def _make_write_result(self, request, snapshot):
        ready = snapshot["io_read_3_ready"].as_int()
        accepted = ready == 0
        return WriteResult(
            request=request,
            offered=True,
            accepted=accepted,
            ready=ready,
            snapshot=snapshot,
            completed=accepted,
        )

    async def write(self, idx, way_en, tag):
        request = WriteRequest(idx=idx, way_en=way_en, tag=tag)
        snapshots = await self.run_cycles(
            [
                {
                    "io_write_valid": 1,
                    "io_write_bits_idx": request.idx,
                    "io_write_bits_way_en": request.way_en,
                    "io_write_bits_tag": request.tag,
                }
            ]
        )
        result = self._make_write_result(request, snapshots[0])
        sample_write(request.way_en, request.tag, request.idx, 0)
        return result

    async def write_sequence(self, writes):
        requests = [WriteRequest(idx=idx, way_en=way_en, tag=tag) for idx, way_en, tag in writes]
        cycles = [
            {
                "io_write_valid": 1,
                "io_write_bits_idx": request.idx,
                "io_write_bits_way_en": request.way_en,
                "io_write_bits_tag": request.tag,
            }
            for request in requests
        ]
        snapshots = await self.run_cycles(cycles)
        results = [self._make_write_result(request, snapshot) for request, snapshot in zip(requests, snapshots)]
        for request in requests:
            sample_write(request.way_en, request.tag, request.idx, 1 if len(requests) > 1 else 0)
        return results

    async def read(self, port, idx):
        request = ReadRequest(port=port, idx=idx)
        snapshots = await self.run_cycles(
            [{f"io_read_{request.port}_valid": 1, f"io_read_{request.port}_bits_idx": request.idx}]
        )
        result = self._make_read_result(request, snapshots[0], bool(snapshots[0]["io_read_3_ready"].as_int()))
        for way in range(4):
            sample_read(request.port, way, request.idx, 0)
        return result

    async def read_sequence(self, port, indices):
        requests = [ReadRequest(port=port, idx=idx) for idx in indices]
        cycles = [
            {f"io_read_{request.port}_valid": 1, f"io_read_{request.port}_bits_idx": request.idx}
            for request in requests
        ]
        snapshots = await self.run_cycles(cycles)
        results = [
            self._make_read_result(request, snapshot, bool(snapshot["io_read_3_ready"].as_int()))
            for request, snapshot in zip(requests, snapshots)
        ]
        for request in requests:
            for way in range(4):
                sample_read(request.port, way, request.idx, 0)
        return results

    async def read_ports(self, requests):
        parsed = [ReadRequest(port=port, idx=idx) for port, idx in requests]
        if len({request.port for request in parsed}) != len(parsed):
            raise ValueError("duplicate read port in one cycle")
        overrides = {}
        for request in parsed:
            overrides[f"io_read_{request.port}_valid"] = 1
            overrides[f"io_read_{request.port}_bits_idx"] = request.idx
        snapshots = await self.run_cycles([overrides])
        snapshot = snapshots[0]
        accepted = bool(snapshot["io_read_3_ready"].as_int())
        results = [self._make_read_result(request, snapshot, accepted) for request in parsed]
        mode = 1 if len({request.idx for request in parsed}) == 1 else 2
        for request in parsed:
            for way in range(4):
                sample_read(request.port, way, request.idx, mode)
        return results

    async def conflict(self, write_idx, way_en, tag, read_port, read_idx):
        write_request = WriteRequest(idx=write_idx, way_en=way_en, tag=tag)
        read_request = ReadRequest(port=read_port, idx=read_idx)
        overrides = {
            "io_write_valid": 1,
            "io_write_bits_idx": write_request.idx,
            "io_write_bits_way_en": write_request.way_en,
            "io_write_bits_tag": write_request.tag,
            f"io_read_{read_request.port}_valid": 1,
            f"io_read_{read_request.port}_bits_idx": read_request.idx,
        }
        snapshots = await self.run_cycles([overrides])
        snapshot = snapshots[0]
        write_result = self._make_write_result(write_request, snapshot)
        read_result = self._make_read_result(read_request, snapshot, False)
        sample_write(write_request.way_en, write_request.tag, write_request.idx, 0)
        sample_conflict(2 if write_request.idx == read_request.idx else 3)
        return ConflictResult(
            write_request=write_request,
            read_request=read_request,
            write_result=write_result,
            read_result=read_result,
            snapshot=snapshot,
        )

    async def mbist_write(self, array_id, addr, payload, wmask, addr_rd=None, all_mode=0):
        request = MbistRequest(
            array_id=array_id,
            op="write",
            addr=addr,
            payload=payload,
            wmask=wmask,
            addr_rd=addr_rd,
            all_mode=all_mode,
        )
        actual_addr_rd = request.addr if request.addr_rd is None else request.addr_rd
        cycle = {
            "boreChildrenBd_bore_array": request.array_id,
            "boreChildrenBd_bore_all": request.all_mode,
            "boreChildrenBd_bore_req": 1,
            "boreChildrenBd_bore_writeen": 1,
            "boreChildrenBd_bore_be": request.wmask,
            "boreChildrenBd_bore_addr": request.addr,
            "boreChildrenBd_bore_addr_rd": actual_addr_rd,
            "boreChildrenBd_bore_indata": request.payload,
        }
        snapshots = await self.run_cycles([cycle, {}])
        sample_mbist(request.array_id, 1, request.wmask, request.payload, request.all_mode)
        return MbistResult(
            request=request,
            offered=True,
            ack=snapshots[0]["boreChildrenBd_bore_ack"].as_int(),
            outdata=snapshots[-1]["boreChildrenBd_bore_outdata"].as_int(),
            snapshots=tuple(snapshots),
            completed=True,
        )

    async def mbist_read(self, array_id, addr, addr_rd=None, all_mode=0):
        request = MbistRequest(
            array_id=array_id,
            op="read",
            addr=addr,
            addr_rd=addr_rd,
            all_mode=all_mode,
        )
        actual_addr_rd = request.addr if request.addr_rd is None else request.addr_rd
        cycle = {
            "boreChildrenBd_bore_array": request.array_id,
            "boreChildrenBd_bore_all": request.all_mode,
            "boreChildrenBd_bore_req": 1,
            "boreChildrenBd_bore_readen": 1,
            "boreChildrenBd_bore_addr": request.addr,
            "boreChildrenBd_bore_addr_rd": actual_addr_rd,
        }
        snapshots = await self.run_cycles([cycle, {}, {}, {}])
        sample_mbist(request.array_id, 0, request.wmask, request.payload, request.all_mode)
        return MbistResult(
            request=request,
            offered=True,
            ack=snapshots[0]["boreChildrenBd_bore_ack"].as_int(),
            outdata=snapshots[-1]["boreChildrenBd_bore_outdata"].as_int(),
            snapshots=tuple(snapshots),
            completed=True,
        )

    def sample_outputs(self):
        return self.outputs.sample()


def response_words(snapshot, port):
    return [snapshot[f"io_resp_{port}_{way}"].as_int() for way in range(4)]


def all_response_words(snapshot):
    return {port: response_words(snapshot, port) for port in range(4)}


__all__ = [
    "DuplicatedTagArrayEnv",
    "INPUT_PORT_NAMES",
    "OUTPUT_PORT_NAMES",
    "bind_dut",
    "bind_inputs",
    "bind_outputs",
    "response_words",
    "all_response_words",
]
