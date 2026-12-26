from __future__ import annotations

from dataclasses import dataclass

from toffee import Bundle, CombStable, Execution, Field, RisingEdge, XCommClockBackend

from suites.memblock.dcache.testbenches.counter_filter.coverage.ucagent import CounterFilterCoverage, enq_relation
from suites.memblock.dcache.testbenches.counter_filter.model.ucagent import CounterFilterModel


def _validate_idx(idx: int) -> int:
    if type(idx) is not int or not 0 <= idx <= 0xFF:
        raise ValueError(f"invalid idx: {idx!r}")
    return idx


def _validate_way(way: int) -> int:
    if type(way) is not int or not 0 <= way <= 0x3:
        raise ValueError(f"invalid way: {way!r}")
    return way


@dataclass(frozen=True)
class LoadRequest:
    idx: int
    way: int

    def __post_init__(self) -> None:
        _validate_idx(self.idx)
        _validate_way(self.way)


@dataclass(frozen=True)
class QueryRequest:
    idx: int
    way: int
    valid: bool = True

    def __post_init__(self) -> None:
        _validate_idx(self.idx)
        _validate_way(self.way)
        if type(self.valid) is not bool:
            raise ValueError(f"query valid must be bool: {self.valid!r}")


@dataclass(frozen=True)
class CycleResult:
    hits: tuple[int, int, int]
    expected: tuple[int, int, int]
    occupancy: int
    wrapped: bool
    response_widths: tuple[int, int, int]


def _normalize_loads(loads) -> tuple[tuple[int, int] | None, ...]:
    values = list(loads)
    if len(values) > 3:
        raise ValueError("at most three load ports may be driven per cycle")
    while len(values) < 3:
        values.append(None)
    normalized = []
    for load in values:
        if load is None:
            normalized.append(None)
        elif isinstance(load, LoadRequest):
            normalized.append((load.idx, load.way))
        elif isinstance(load, tuple) and len(load) == 2:
            idx, way = load
            normalized.append((_validate_idx(idx), _validate_way(way)))
        else:
            raise ValueError(f"invalid load request: {load!r}")
    return tuple(normalized)


def _normalize_queries(queries) -> tuple[tuple[int, int, bool], ...]:
    values = list(queries)
    if len(values) > 3:
        raise ValueError("at most three query ports may be driven per cycle")
    while len(values) < 3:
        values.append(None)
    normalized = []
    for query in values:
        if query is None:
            normalized.append((0, 0, False))
        elif isinstance(query, QueryRequest):
            normalized.append((query.idx, query.way, query.valid))
        elif isinstance(query, tuple) and len(query) == 3:
            idx, way, valid = query
            if type(valid) is not bool:
                raise ValueError(f"query valid must be bool: {valid!r}")
            normalized.append((_validate_idx(idx), _validate_way(way), valid))
        else:
            raise ValueError(f"invalid query request: {query!r}")
    return tuple(normalized)


class CounterFilterEnv:
    def __init__(
        self,
        dut,
        coverage: CounterFilterCoverage | None = None,
        ut_check=None,
    ) -> None:
        self.dut = dut
        self.coverage = coverage
        self.check = ut_check
        self.model = CounterFilterModel()
        self.recent_hits: set[tuple[int, int]] = set()
        self.cycles = 0

        dut.InitClock("clock")
        self.clock = dut.clock
        self.control = Bundle.bind(dut, {"reset": Field("reset", width=1)})
        self.inputs = Bundle.bind(
            dut,
            {
                "ld_valid_0": Field("io_ld_in_0_valid", width=1),
                "ld_idx_0": Field("io_ld_in_0_bits_idx", width=8),
                "ld_way_0": Field("io_ld_in_0_bits_way", width=2),
                "ld_valid_1": Field("io_ld_in_1_valid", width=1),
                "ld_idx_1": Field("io_ld_in_1_bits_idx", width=8),
                "ld_way_1": Field("io_ld_in_1_bits_way", width=2),
                "ld_valid_2": Field("io_ld_in_2_valid", width=1),
                "ld_idx_2": Field("io_ld_in_2_bits_idx", width=8),
                "ld_way_2": Field("io_ld_in_2_bits_way", width=2),
                "query_valid_0": Field("io_query_0_req_valid", width=1),
                "query_idx_0": Field("io_query_0_req_bits_idx", width=8),
                "query_way_0": Field("io_query_0_req_bits_way", width=2),
                "query_valid_1": Field("io_query_1_req_valid", width=1),
                "query_idx_1": Field("io_query_1_req_bits_idx", width=8),
                "query_way_1": Field("io_query_1_req_bits_way", width=2),
                "query_valid_2": Field("io_query_2_req_valid", width=1),
                "query_idx_2": Field("io_query_2_req_bits_idx", width=8),
                "query_way_2": Field("io_query_2_req_bits_way", width=2),
            },
        )
        self.outputs = Bundle.bind(
            dut,
            {
                "resp_0": Field("io_query_0_resp", width=1),
                "resp_1": Field("io_query_1_resp", width=1),
                "resp_2": Field("io_query_2_resp", width=1),
            },
        )
        for pin in self.control.values():
            pin.AsImmWrite()
        for pin in self.inputs.values():
            pin.AsImmWrite()
        self.backend = XCommClockBackend(dut.GetXClock())

    def close(self) -> None:
        self.backend.close()

    def _drive_idle_inputs(self) -> None:
        self.inputs.drive(
            {
                "ld_valid_0": 0,
                "ld_idx_0": 0,
                "ld_way_0": 0,
                "ld_valid_1": 0,
                "ld_idx_1": 0,
                "ld_way_1": 0,
                "ld_valid_2": 0,
                "ld_idx_2": 0,
                "ld_way_2": 0,
                "query_valid_0": 0,
                "query_idx_0": 0,
                "query_way_0": 0,
                "query_valid_1": 0,
                "query_idx_1": 0,
                "query_way_1": 0,
                "query_valid_2": 0,
                "query_idx_2": 0,
                "query_way_2": 0,
            }
        )

    def _drive_cycle_inputs(
        self,
        loads: tuple[tuple[int, int] | None, ...],
        queries: tuple[tuple[int, int, bool], ...],
    ) -> None:
        values = {}
        for port, load in enumerate(loads):
            if load is None:
                idx, way, valid = 0, 0, 0
            else:
                idx, way = load
                valid = 1
            values[f"ld_valid_{port}"] = valid
            values[f"ld_idx_{port}"] = idx
            values[f"ld_way_{port}"] = way
        for port, query in enumerate(queries):
            idx, way, valid = query
            values[f"query_valid_{port}"] = int(valid)
            values[f"query_idx_{port}"] = idx
            values[f"query_way_{port}"] = way
        self.inputs.drive(values)

    def check_widths(self, matrix_id: str | None = None) -> tuple[int, int, int]:
        snapshot = self.outputs.sample()
        actual = tuple(snapshot[f"resp_{port}"].width for port in range(3))
        if matrix_id is not None and self.check is not None:
            self.check(matrix_id, expected=(1, 1, 1), actual=actual)
        return actual

    async def _sample_queries(
        self,
        load_ports: tuple[tuple[int, int] | None, ...],
        query_ports: tuple[tuple[int, int, bool], ...],
        *,
        matrix_id: str | None,
        reset_mode: str,
        timing: str,
    ) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
        self.control.drive({"reset": 0})
        self._drive_cycle_inputs(load_ports, query_ports)
        await CombStable()
        snapshot = self.outputs.sample()
        actual = tuple(snapshot[f"resp_{port}"].as_int() for port in range(3))
        widths = tuple(snapshot[f"resp_{port}"].width for port in range(3))
        expected = tuple(
            int(self.model.query(idx, way, valid))
            for idx, way, valid in query_ports
        )

        occupancy = self.model.occupancy
        for port, (idx, way, valid) in enumerate(query_ports):
            result = "invalid" if not valid else ("hit" if actual[port] else "miss")
            age = self.model.matching_age(idx, way) if expected[port] else None
            expired = False
            if expected[port]:
                self.recent_hits.add((idx, way))
            elif valid and (idx, way) in self.recent_hits:
                expired = True
                self.recent_hits.discard((idx, way))
            if self.coverage is not None:
                self.coverage.sample_query(
                    port=port,
                    result=result,
                    idx=idx,
                    way=way,
                    occupancy=occupancy,
                    reset_mode=reset_mode,
                    timing=timing,
                    age=age,
                    expired=expired,
                )

        if matrix_id is not None and self.check is not None:
            self.check(matrix_id, expected=expected, actual=actual)
        return actual, expected, widths

    async def reset(self, *, cycles: int = 5, settle: bool = True) -> None:
        if type(cycles) is not int or cycles < 1:
            raise ValueError(f"reset cycles must be positive: {cycles!r}")
        async with Execution(self.backend):
            self.control.drive({"reset": 1})
            self._drive_idle_inputs()
            await CombStable()
            for _ in range(cycles):
                await RisingEdge(self.clock)
            self.control.drive({"reset": 0})
            if settle:
                await RisingEdge(self.clock)
            self.model = CounterFilterModel()
            self.recent_hits.clear()
            self.cycles = 0

    async def query(
        self,
        queries=(),
        *,
        matrix_id: str | None = None,
        reset_mode: str = "normal",
        timing: str = "steady",
    ) -> CycleResult:
        query_ports = _normalize_queries(queries)
        async with Execution(self.backend):
            actual, expected, widths = await self._sample_queries(
                (None, None, None),
                query_ports,
                matrix_id=matrix_id,
                reset_mode=reset_mode,
                timing=timing,
            )
            return CycleResult(
                hits=actual,
                expected=expected,
                occupancy=self.model.occupancy,
                wrapped=False,
                response_widths=widths,
            )

    async def step(
        self,
        loads=(),
        queries=(),
        *,
        context: str = "cycle",
        matrix_id: str | None = None,
        reset_mode: str = "normal",
        timing: str = "steady",
    ) -> CycleResult:
        load_ports = _normalize_loads(loads)
        query_ports = _normalize_queries(queries)
        load_list = [load for load in load_ports if load is not None]

        async with Execution(self.backend):
            actual, expected, widths = await self._sample_queries(
                load_ports,
                query_ports,
                matrix_id=matrix_id,
                reset_mode=reset_mode,
                timing=timing,
            )
            event = self.model.step(load_list)
            if self.coverage is not None:
                self.coverage.sample_enq(
                    ports_used=len(load_list),
                    relation=enq_relation(load_list),
                    occupancy_before=event["occupancy_before"],
                    occupancy_after=event["occupancy"],
                    wrapped=event["wrapped"],
                )
            await RisingEdge(self.clock)
            self.cycles += 1
            return CycleResult(
                hits=actual,
                expected=expected,
                occupancy=event["occupancy"],
                wrapped=event["wrapped"],
                response_widths=widths,
            )

    async def enqueue(
        self,
        loads,
        *,
        matrix_id: str | None = None,
        reset_mode: str = "normal",
        timing: str = "steady",
        context: str = "enqueue",
    ) -> CycleResult:
        return await self.step(
            loads=loads,
            queries=(),
            context=context,
            matrix_id=matrix_id,
            reset_mode=reset_mode,
            timing=timing,
        )

    async def tick(
        self,
        *,
        matrix_id: str | None = None,
        reset_mode: str = "normal",
        timing: str = "steady",
    ) -> CycleResult:
        return await self.step(
            loads=(),
            queries=(),
            matrix_id=matrix_id,
            reset_mode=reset_mode,
            timing=timing,
        )

    async def drain(self, cycles: int) -> None:
        if type(cycles) is not int or cycles < 0:
            raise ValueError(f"drain cycles must be non-negative: {cycles!r}")
        for _ in range(cycles):
            await self.tick()

    async def finish(self, *, observe_cycles: int = 0) -> int:
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(f"observe_cycles must be non-negative: {observe_cycles!r}")
        for _ in range(observe_cycles):
            await self.tick()
        return self.model.occupancy
