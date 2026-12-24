"""Transaction environment for the IssuePipeFaluFmulFcvtFcmp native DUT.

One :class:`toffee.Execution` owns the real ``XClock`` (``XCommClockBackend``) and
is the only clock advancer.  It manages:

* an ``issue_in`` driver (:class:`toffee.SyncSingleCycleDriver`) that drives a
  complete ``in_is0Next`` bundle for exactly one clock and then restores idle;
* a level driver (:class:`toffee.SignalDriver`) that owns every other non-control
  input channel so a signal has a single owner;
* a :class:`toffee.SamplingMonitor` that snapshots all output channels on the
  rising edge of the real clock;
* an :class:`env.checker.IndependentChecker` that compares those snapshots with
  expectations derived only from the driven request history.

The environment never calls ``Step`` itself (the Execution is the single
advancer), never resets or injects responses at teardown, and never derives an
expected value from a DUT output.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from toffee import (
    ClockCycles,
    Execution,
    SamplingMonitor,
    SignalDriver,
    SyncSingleCycleDriver,
    XCommClockBackend,
    RisingEdge,
)
from toffee.signals import write_signal

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env.bundle import build_bundles
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env.checker import (
    IndependentChecker,
    ResponseEvent,
    Snapshot,
    UopOffer,
    WritebackEvent,
)


def _load_functional_coverage():
    """Load ``ut_project/coverage.py`` by path without shadowing the stdlib.

    A bare ``import coverage`` would pick up the installed third-party
    ``coverage`` package used by pytest-cov, so the project model is loaded
    under a private module name instead.
    """
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location(
        "issuepipe_functional_coverage", path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load functional coverage model at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

#: Observe channels sampled together on every rising edge (same-tick snapshot).
OBSERVE_CHANNELS = ("response", "fp_rd_if", "wakeup", "ex0", "writeback")

#: Target tags for the writeback check: an FADD/FMA or other latency=1 request
#: writes the FP register file when ``fpWen`` is set.
_ISSUE_DEFAULTS = dict(
    fu_type=0,
    opcode=0,
    rob_flag=0,
    rob_value=0,
    rob_is_former=0,
    chanel_idx=0,
    uop_idx=0,
    fp_ren=(0, 0, 0),
    gp_ren=(0, 0, 0),
    vp_ren=(0, 0, 0),
    psrc=(0, 0, 0),
    bypass_delay=(0, 0, 0),
    bypass_source=(0, 0, 0),
    fma_src3_wait=0,
    fma_src3_load_m4=0,
    gp_wen=0,
    fp_wen=0,
    vp_wen=0,
    pdest=0,
    v0_wen=0,
    vl_wen=0,
    fflags_wen=0,
    latency=1,
    src12_rev=0,
    frm=0,
)

#: A legal transaction must name its identity and write obligation explicitly.
#: Optional source/bypass fields may keep their documented defaults; an unknown
#: name is rejected rather than ignored, and a missing required field is
#: rejected rather than silently zero-filled.
REQUIRED_OFFER_FIELDS = frozenset(
    {
        "rob_flag",
        "rob_value",
        "rob_is_former",
        "fu_type",
        "opcode",
        "latency",
        "pdest",
        "fp_wen",
        "gp_wen",
    }
)

#: Legal bit widths for scalar request fields (design spec port widths).
_SCALAR_WIDTHS = {
    "fu_type": 32,
    "opcode": 12,
    "rob_flag": 1,
    "rob_value": 8,
    "rob_is_former": 1,
    "chanel_idx": 3,
    "uop_idx": 3,
    "fma_src3_wait": 2,
    "fma_src3_load_m4": 1,
    "gp_wen": 1,
    "fp_wen": 1,
    "vp_wen": 1,
    "pdest": 8,
    "v0_wen": 1,
    "vl_wen": 1,
    "fflags_wen": 1,
    "latency": 3,
    "src12_rev": 1,
    "frm": 3,
}

#: The three-source fields are fixed-length tuples with per-element widths.
_TUPLE_WIDTHS = {
    "fp_ren": 1,
    "gp_ren": 1,
    "vp_ren": 1,
    "psrc": 8,
    "bypass_delay": 2,
    "bypass_source": 4,
}


def _check_bit_field(name: str, value) -> None:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TypeError(f"request field {name!r} must be an int, got {type(value)!r}")
    width = _SCALAR_WIDTHS[name]
    if value < 0 or value >= (1 << width):
        raise ValueError(
            f"request field {name!r}={value} is outside its legal {width}-bit domain"
        )


def validate_offer_fields(overrides: dict) -> None:
    """Reject unknown, missing or out-of-domain request fields."""
    unknown = sorted(set(overrides) - set(_ISSUE_DEFAULTS))
    if unknown:
        raise KeyError(
            f"unknown request fields {unknown}; refusing to ignore or zero-fill"
        )
    missing = sorted(REQUIRED_OFFER_FIELDS - set(overrides))
    if missing:
        raise KeyError(
            f"missing required request fields {missing}; refusing to zero-fill"
        )
    for name, width in _SCALAR_WIDTHS.items():
        if name in overrides:
            _check_bit_field(name, overrides[name])
    for name, width in _TUPLE_WIDTHS.items():
        if name not in overrides:
            continue
        value = overrides[name]
        if not isinstance(value, (tuple, list)) or len(value) != 3:
            raise ValueError(
                f"request field {name!r} must be a 3-element tuple, got {value!r}"
            )
        for index, item in enumerate(value):
            if isinstance(item, bool):
                item = int(item)
            if not isinstance(item, int):
                raise TypeError(
                    f"request field {name!r}[{index}] must be an int, got {item!r}"
                )
            if item < 0 or item >= (1 << width):
                raise ValueError(
                    f"request field {name!r}[{index}]={item} is outside its "
                    f"legal {width}-bit domain"
                )


class LevelDriver(SignalDriver):
    """Single owner of every non-``issue_in``/non-control input channel."""

    def __init__(self, channels, *, clock, name: str = "input_levels") -> None:
        signals = [
            leaf
            for channel in channels
            for _, leaf in channel.bundle.leaves()
        ]
        super().__init__(signals, name=name)
        self._clock = clock
        self._channels = {channel.spec.name: channel for channel in channels}
        self._values = {
            channel.spec.name: {port: 0 for port in channel.ports}
            for channel in channels
        }

    def set(self, channel: str, values: dict[str, int]) -> None:
        try:
            current = self._values[channel]
            spec = self._channels[channel]
        except KeyError as error:
            raise KeyError(f"unknown level channel {channel!r}") from error
        unknown = sorted(set(values) - set(current))
        if unknown:
            raise KeyError(f"{channel}: unknown fields {unknown}")
        updated = dict(current)
        updated.update(values)
        spec.drive(updated)
        self._values[channel] = updated

    def value(self, channel: str, port: str) -> int:
        return self._values[channel][port]

    async def send(self, transaction):
        """Drive one channel's full level map and hold it for one clock.

        ``transaction`` is ``(channel_name, field→value)``. The environment
        normally uses :meth:`set`; this asynchronous form exists so the driver
        satisfies the ``Driver.send`` contract without a placeholder body.
        """
        channel, values = transaction
        self.set(channel, values)
        return await ClockCycles(self._clock, 1)


class IssuePipeFaluFmulFcvtFcmpEnv:
    """Real transaction environment bound to one registered native DUT."""

    def __init__(self, dut):
        self.dut = dut
        self.bundles = build_bundles(dut)
        self.checker = IndependentChecker()
        self._snapshots: list[Snapshot] = []
        self._processed = 0
        self._started = False

        issue = self.bundles.channel("issue_in")
        self._issue_ports = issue.ports
        self._issue_driver = SyncSingleCycleDriver(
            clock=dut.clock,
            bits=issue.bundle,
            idle={port: 0 for port in issue.ports},
            name="issue_in",
            encoder=lambda request: request,
        )
        level_channels = [
            spec
            for spec in self.bundles.channels.values()
            if spec.role == "drive" and spec.spec.name not in ("issue_in", "control")
        ]
        self._level_driver = LevelDriver(level_channels, clock=dut.clock)
        self._observe = {
            name: self.bundles.channel(name) for name in OBSERVE_CHANNELS
        }
        self._monitor = SamplingMonitor(
            RisingEdge(dut.clock),
            capture=self._capture,
            delivery="latest",
            capacity=8,
        )
        self.backend = None
        self.execution = None
        self._coverage_model = None
        self.functional_coverage = ()

    # -- functional coverage ----------------------------------------------
    def _build_functional_coverage(self, sample_clock):
        """Bind the real-port functional cover groups on the backend clock.

        ``sample_clock`` must be the clock owned by the Execution backend, so
        the sampling trigger and the advancing clock are the same source.  The
        groups observe the same real exported ports the monitor samples and
        never read a DUT output to derive an expected value.  They are attached
        to this environment's single Execution so the signed full run records
        the functional bins alongside the independent checker comparisons.
        """
        model = _load_functional_coverage()
        fields = {}
        missing = []
        for name in model.all_observed_fields():
            try:
                fields[name] = getattr(self.dut, name)
            except AttributeError:
                missing.append(name)
        if missing:
            raise RuntimeError(
                "functional coverage references ports absent from the native "
                f"DUT: {missing}"
            )
        self._coverage_model = model
        return model.build_functional_coverage(
            sample_clock, fields, instance_prefix="issuepipe"
        )

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self):
        if self._started:
            raise RuntimeError("environment already started")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.functional_coverage = self._build_functional_coverage(
            self.backend.clock
        )
        self.execution = Execution(
            self.backend,
            drivers=[self._issue_driver, self._level_driver],
            monitors=[self._monitor],
            coverage=list(self.functional_coverage),
        )
        await self.execution.__aenter__()
        self._started = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._started = False

    async def reset(self, cycles: int = 2) -> None:
        """Apply the asynchronous active-high reset and release it."""
        write_signal(self.dut.reset, 1, "reset")
        await ClockCycles(self.dut.clock, cycles)
        write_signal(self.dut.reset, 0, "reset")
        await ClockCycles(self.dut.clock, 1)
        self._process_new()
        # A reset must leave the observed state empty; abort otherwise.
        last = self._snapshots[-1]
        if last.channel("ex0").get("out_ex0_valid"):
            raise AssertionError("reset did not clear out_ex0_valid")
        if last.channel("writeback").get("out_robWbNext_valid"):
            raise AssertionError("reset did not clear out_robWbNext_valid")

    # -- observation -------------------------------------------------------
    def _capture(self, event) -> Snapshot:
        channels = {
            name: channel.bundle.sample().as_dict()
            for name, channel in self._observe.items()
        }
        snapshot = Snapshot(tick=event.tick, channels=channels)
        self._snapshots.append(snapshot)
        return snapshot

    def _process_new(self) -> None:
        while self._processed < len(self._snapshots):
            self.checker.observe(self._snapshots[self._processed])
            self._processed += 1

    def observations(self) -> list[Snapshot]:
        return list(self._snapshots)

    # -- stimulus ----------------------------------------------------------
    def _issue_bits(self, **overrides) -> dict[str, int]:
        values = {port: 0 for port in self._issue_ports}
        cfg = dict(_ISSUE_DEFAULTS)
        cfg.update(overrides)
        values["in_is0Next_valid"] = 1
        values["in_is0Next_bits_fuType"] = cfg["fu_type"]
        values["in_is0Next_bits_opcode"] = cfg["opcode"]
        values["in_is0Next_bits_robIdx_flag"] = cfg["rob_flag"]
        values["in_is0Next_bits_robIdx_value"] = cfg["rob_value"]
        values["in_is0Next_bits_robIdx_isFormer"] = cfg["rob_is_former"]
        values["in_is0Next_bits_chanelIdx"] = cfg["chanel_idx"]
        values["in_is0Next_bits_uopIdx"] = cfg["uop_idx"]
        for index in range(3):
            values[f"in_is0Next_bits_fpRen_{index}"] = cfg["fp_ren"][index]
            values[f"in_is0Next_bits_gpRen_{index}"] = cfg["gp_ren"][index]
            values[f"in_is0Next_bits_vpRen_{index}"] = cfg["vp_ren"][index]
            values[f"in_is0Next_bits_psrc_{index}"] = cfg["psrc"][index]
            values[f"in_is0Next_bits_bypassDelay_{index}"] = cfg["bypass_delay"][index]
            values[f"in_is0Next_bits_bypassSource_{index}_idx"] = cfg["bypass_source"][index]
        values["in_is0Next_bits_fmaSrc3Wait"] = cfg["fma_src3_wait"]
        values["in_is0Next_bits_fmaSrc3LoadM4"] = cfg["fma_src3_load_m4"]
        values["in_is0Next_bits_gpWen"] = cfg["gp_wen"]
        values["in_is0Next_bits_fpWen"] = cfg["fp_wen"]
        values["in_is0Next_bits_vpWen"] = cfg["vp_wen"]
        values["in_is0Next_bits_pdest"] = cfg["pdest"]
        values["in_is0Next_bits_v0Wen"] = cfg["v0_wen"]
        values["in_is0Next_bits_vlWen"] = cfg["vl_wen"]
        values["in_is0Next_bits_fflagsWen"] = cfg["fflags_wen"]
        values["in_is0Next_bits_latency"] = cfg["latency"]
        values["in_is0Next_bits_src12Rev"] = cfg["src12_rev"]
        values["in_is0Next_bits_frm"] = cfg["frm"]
        return values

    def set_levels(self, channel: str, values: dict[str, int]) -> None:
        self._level_driver.set(channel, values)

    async def offer(self, **overrides) -> UopOffer:
        """Emit one ``in_is0Next`` request and record its acceptance.

        ``offer`` drives the complete bundle for exactly one rising edge; this
        DUT has no ``ready``.  Acceptance is that valid edge, not a later
        response: the returned :class:`UopOffer` is marked ``accepted`` after
        the edge fires.  Responses and writebacks are separate events obtained
        through :meth:`response_events` and :meth:`writeback_events`; draining
        and conservation are checked by :meth:`finish`.
        """
        validate_offer_fields(overrides)
        cfg = dict(_ISSUE_DEFAULTS)
        cfg.update(overrides)
        values = self._issue_bits(**overrides)
        await self._issue_driver.send(values)
        self._process_new()
        levels = self._level_driver._values
        offer = self.checker.record_offer(
            rob_flag=cfg["rob_flag"],
            rob_value=cfg["rob_value"],
            rob_is_former=cfg["rob_is_former"],
            fu_type=cfg["fu_type"],
            opcode=cfg["opcode"],
            latency=cfg["latency"],
            frm=cfg["frm"],
            live_frm=levels["frm"]["in_frm"],
            pdest=cfg["pdest"],
            fp_wen=cfg["fp_wen"],
            gp_wen=cfg["gp_wen"],
            fp_ren=tuple(cfg["fp_ren"]),
            bypass_delay=tuple(cfg["bypass_delay"]),
            bypass_source=tuple(cfg["bypass_source"]),
            fp_rd_data=tuple(
                levels["is1FpRdDataNext"][f"in_is1FpRdDataNext_{i}_data"]
                for i in range(3)
            ),
            fp_wb_next=tuple(
                levels["fpWb0Next"][f"in_fpWb0Next_{i}"] for i in range(3)
            ),
            fp_wb0=tuple(levels["fpWb0"][f"in_fpWb0_{i}"] for i in range(3)),
        )
        tick = self._snapshots[-1].tick if self._snapshots else None
        self.checker.mark_accepted(offer, tick=tick)
        return offer

    def accepted_offers(self) -> list[UopOffer]:
        """Return the requests accepted at a valid rising edge (no ready)."""
        return [offer for offer in self.checker.offers if offer.accepted]

    def response_events(self) -> list[ResponseEvent]:
        """Return observed response-group events (stage/phase only, O-RESP-ID)."""
        self._process_new()
        stages = (
            ("is0", "out_is0Resp_"),
            ("is1", "out_is1Resp_"),
            ("ex0", "out_ex0Resp_"),
            ("ex1", "out_ex1Resp_"),
        )
        events: list[ResponseEvent] = []
        for snapshot in self._snapshots:
            resp = snapshot.channel("response")
            for stage, prefix in stages:
                success = resp.get(f"{prefix}success", 0)
                fail = resp.get(f"{prefix}fail", 0)
                cancel = tuple(resp.get(f"{prefix}srcCancel_{i}", 0) for i in range(3))
                if success or fail or any(cancel):
                    events.append(
                        ResponseEvent(
                            tick=snapshot.tick,
                            stage=stage,
                            success=success,
                            fail=fail,
                            src_cancel=cancel,
                        )
                    )
            if resp.get("out_ex0RespFailLat1Next"):
                events.append(
                    ResponseEvent(
                        tick=snapshot.tick,
                        stage="ex0-fail-lat1next",
                        success=0,
                        fail=1,
                        src_cancel=(0, 0, 0),
                    )
                )
        return events

    def writeback_events(self) -> list[WritebackEvent]:
        """Return observed writebacks joined by robIdx on the same edge."""
        self._process_new()
        events: list[WritebackEvent] = []
        for snapshot in self._snapshots:
            wb = snapshot.channel("writeback")
            if not wb.get("out_robWbNext_valid"):
                continue
            events.append(
                WritebackEvent(
                    tick=snapshot.tick,
                    rob_key=(
                        wb["out_robWbNext_bits_robIdx_flag"],
                        wb["out_robWbNext_bits_robIdx_value"],
                        wb["out_robWbNext_bits_robIdx_isFormer"],
                    ),
                    fp_wen=wb["out_fpWbNext_wen"],
                    gp_wen=wb["out_gpWbNext_wen"],
                    fp_pdest=wb["out_fpWbNext_pdest"],
                    gp_pdest=wb["out_gpWbNext_pdest"],
                    fp_data=wb["out_fpWbNext_data"],
                    gp_data=wb["out_gpWbNext_data"],
                    fflags=wb["out_robWbNext_bits_fflags"],
                )
            )
        return events

    async def idle(self, cycles: int = 1) -> None:
        """Offer an idle cycle (valid=0) so the pipeline can drain."""
        idle = {port: 0 for port in self._issue_ports}
        for _ in range(cycles):
            await self._issue_driver.send(idle)
        self._process_new()

    async def finish(self, observe_cycles: int = 4) -> None:
        """Drain fixed-latency results and check completion without debt-paying."""
        await self.idle(observe_cycles)
        self._process_new()
        self.checker.finalize(require_complete=True)
