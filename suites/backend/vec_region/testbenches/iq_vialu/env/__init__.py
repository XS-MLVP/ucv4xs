"""IssueQueueVialu transaction environment.

One ``Execution`` owns ``XCommClockBackend(dut.GetXClock())``, a single input
driver and one rising-edge sampler.  Tests call the transaction methods below;
they never write or poll physical pins, and the environment waits for clock
cycles through Toffee triggers instead of calling ``dut.Step``.

Expected values come from the independent ``checker.IssueQueueModel`` that is
fed only by the sampled input history.  The actual ``out_validNum`` and
``out_canAccept`` are compared each edge through a Toffee ``Scoreboard``.  The
ledger keeps offered/accepted/rejected/completed/cancelled/outstanding
identities and ``finish`` refuses to close with broken conservation.
"""

from dataclasses import dataclass

from toffee import Execution, Scoreboard, XCommClockBackend

from suites.backend.vec_region.testbenches.iq_vialu.checker import (
    CheckerError,
    ContractError,
    IssueQueueModel,
    identity_from_enq,
)
from .bundle import (
    BundleContractError,
    ClaimRegistry,
    IssueQueueVialuBundle,
    OwnershipError,
    PORT_FIELDS,
    PortField,
)
from .driver import IDLE_OWNER, IssueQueueDriver
from .monitor import CycleSnapshot, IssueQueueMonitor


_INPUT_WIDTH = {
    field.name: field.width for field in PORT_FIELDS if field.direction == "in"
}
_ENQ_SUFFIX_WIDTH = {
    field.name[len("enq0_bits_"):]: field.width
    for field in PORT_FIELDS
    if field.name.startswith("enq0_bits_")
}
# Identity fields an offer must state explicitly.  Other payload leaves keep
# their documented idle value because a zero-bit value is a legal encoding for
# them; the environment never invents a missing identity.
_REQUIRED_ENQ_SUFFIXES = ("robIdx_value", "uopIdx")


def _build_formal_coverage_groups(dut, clock=None):
    """Bind the seven formal cover groups to the real DUT pins.

    The project keeps exactly one managed ``Execution`` per test; this is the
    only place the formal functional groups are attached.  ``clock`` is the
    Managed Execution's own backend clock so the cover sampler shares the
    simulation clock.  The auxiliary self-check group stays ``capture=False``
    and is never mixed in here.
    """
    from suites.backend.vec_region.testbenches.iq_vialu.coverage import FORMAL_GROUP_BUILDERS

    return tuple(
        builder(dut, clock=clock) for builder in FORMAL_GROUP_BUILDERS.values()
    )


def _check_value(name, value, width):
    """Reject a value outside the declared physical width of its pin."""
    try:
        ivalue = int(value)
    except (TypeError, ValueError) as error:
        raise ContractError(f"{name}: value {value!r} is not an integer") from error
    if not 0 <= ivalue < (1 << width):
        raise ContractError(f"{name}={ivalue} is outside the {width}-bit domain")
    return ivalue


@dataclass(frozen=True)
class OfferResult:
    """Outcome of one port offer.

    ``offered`` is always true: the request was driven on the pins.  ``accepted``
    means the DUT sampled the request at the request edge, which is a different
    event from the driver call returning.  Neither implies a completed response;
    completion is tracked separately by the ledger and settled by ``finish``.
    """

    port: int
    identity: tuple
    accepted: bool
    snapshot: CycleSnapshot
    offered: bool = True


class IssueQueueVialuEnv:
    def __init__(self, dut, coverage_groups=None):
        self.dut = dut
        self.bundle = IssueQueueVialuBundle.bind(dut)
        self.driver = IssueQueueDriver(self.bundle, dut.clock)
        self.monitor = IssueQueueMonitor(self.bundle)
        self.model = IssueQueueModel()
        self.scoreboard = Scoreboard("issuequeuevialu.occupancy")
        # ``None`` means "attach the formal groups", built in ``start`` once the
        # backend (and its clock) exists.  An explicit iterable is honoured as-is.
        self._coverage_groups = coverage_groups
        self.coverage_groups = tuple(coverage_groups or ())
        self.backend = None
        self.execution = None
        self.snapshots: list[CycleSnapshot] = []
        self._input_names = frozenset(self.driver.input_names)

    async def start(self):
        if self.execution is not None:
            raise RuntimeError("environment already started")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        if self._coverage_groups is None:
            self.coverage_groups = _build_formal_coverage_groups(
                self.dut, self.backend.clock
            )
        else:
            self.coverage_groups = tuple(self._coverage_groups)
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=self.coverage_groups,
        )
        try:
            await self.execution.__aenter__()
        except BaseException:
            self.backend.close()
            self.execution = None
            self.backend = None
            raise
        return self

    async def close(self):
        errors = []
        if self.execution is not None:
            try:
                await self.execution.__aexit__(None, None, None)
            except BaseException as error:
                errors.append(error)
            self.execution = None
        if self.backend is not None:
            try:
                self.backend.close()
            except BaseException as error:
                errors.append(error)
            self.backend = None
        if errors:
            raise errors[0]

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        await self.close()

    def _check_enq_legality(self, plan):
        flush = int(plan.get("flush_valid", 0))
        for port in (0, 1):
            valid = int(plan.get(f"enq{port}_valid", 0))
            if not self.model.legal_offer(port, valid, flush):
                raise ContractError(
                    f"enq{port} offered while its staging slot is occupied and "
                    "not transferring"
                )

    async def _recv_one(self):
        snapshot = await self.monitor.recv_snapshot()
        self.model.step(snapshot.fields, self.scoreboard)
        self.snapshots.append(snapshot)
        return snapshot

    async def _wait_snapshot(self):
        await self.driver.wait_cycles(1)
        return await self._recv_one()

    async def pulse(self, plan):
        """Drive ``plan`` for exactly one sampled edge and return that snapshot.

        The native Picker build observes a Python write at a later DriveStable
        phase.  Staging the request, then applying idle before the request
        becomes visible, yields one and only one hardware edge for the request.
        The bounded scan detects the visible edge; a missing plan is an error,
        not silently ignored.
        """
        self._check_enq_legality(plan)
        target = self._validate_plan(plan)
        self.driver.apply(target)
        await self._wait_snapshot()
        self.driver.apply({})
        snapshot = await self._wait_snapshot()
        for _ in range(5):
            if all(snapshot.get(name, 0) == value for name, value in target.items()):
                return snapshot
            snapshot = await self._wait_snapshot()
        raise ContractError(f"input plan was not observed in the bounded window: {plan}")

    async def cycle(self, plan):
        return await self.pulse(plan)

    async def play(self, plans):
        """Drive one input plan per consecutive sampled edge, return the edges.

        The native Picker applies a Python pin write two sampled rising edges
        after the call, so ``plans[k]`` is applied before edge ``k`` and is the
        visible pin value on edge ``k + 2``.  The returned list therefore holds
        the real sampled snapshot of edge ``k + 2`` for each ``plans[k]``: a plan
        followed by a different plan creates a one-edge value.  Plans are raw
        input dictionaries already resolved to declared DUT pins.
        """
        resolved = [self._validate_plan(dict(plan)) for plan in plans]
        visible = []
        for index in range(len(resolved) + 2):
            target = resolved[index] if index < len(resolved) else {}
            self.driver.apply(target)
            snapshot = await self._wait_snapshot()
            if index >= 2:
                visible.append(snapshot)
        return visible

    async def reset(self, cycles: int = 2):
        self.driver.apply({"reset": 1})
        snapshot = None
        for _ in range(cycles + 2):
            snapshot = await self._wait_snapshot()
        self.driver.apply({"reset": 0})
        for _ in range(2):
            snapshot = await self._wait_snapshot()
        return snapshot

    def _enq_suffix(self, port, key):
        """Map a caller key to one enqueue payload leaf, rejecting unknowns."""
        full_prefix = f"enq{port}_bits_"
        if key in self._input_names:
            if not key.startswith(full_prefix):
                raise ContractError(
                    f"{key!r} is not an enq{port} payload field"
                )
            suffix = key[len(full_prefix):]
        elif key.startswith("bits_"):
            suffix = key[len("bits_"):]
        else:
            suffix = key
        if suffix not in _ENQ_SUFFIX_WIDTH:
            raise ContractError(
                f"unknown enqueue field {key!r} for port {port}"
            )
        return suffix

    def _enq_plan(self, port, fields):
        if port not in (0, 1):
            raise ContractError(f"invalid enqueue port {port}")
        supplied = {}
        for key, value in fields.items():
            if key == "valid":
                continue
            suffix = self._enq_suffix(port, key)
            if suffix in supplied:
                raise ContractError(
                    f"enqueue field {suffix!r} supplied more than once for port {port}"
                )
            supplied[suffix] = _check_value(
                f"enq{port}_{suffix}", value, _ENQ_SUFFIX_WIDTH[suffix]
            )
        missing = [name for name in _REQUIRED_ENQ_SUFFIXES if name not in supplied]
        if missing:
            raise ContractError(
                f"missing required enqueue field(s) for port {port}: {missing}"
            )
        plan = {f"enq{port}_bits_{name}": value for name, value in supplied.items()}
        plan[f"enq{port}_valid"] = 1
        return plan

    def _validate_plan(self, plan):
        target = {}
        for name, value in plan.items():
            width = _INPUT_WIDTH.get(name)
            if width is None:
                raise ContractError(f"{name} is not a declared DUT input")
            target[name] = _check_value(name, value, width)
        return target

    async def _submit_one(self, port, payload, fields):
        merged = dict(payload or {})
        merged.update(fields)
        plan = self._enq_plan(port, merged)
        accepted_before = self.model.ledger.accepted
        snapshot = await self.cycle(plan)
        return OfferResult(
            port=port,
            identity=identity_from_enq(snapshot.fields, port),
            accepted=self.model.ledger.accepted > accepted_before,
            snapshot=snapshot,
        )

    def enq_plan(self, port, payload):
        """Public raw-plan builder used with the per-edge ``play`` API."""
        return self._enq_plan(port, payload)

    async def submit(self, port, payload=None, **fields):
        """Offer one payload on ``port`` and report whether the DUT took it.

        This emits the request.  It does not wait for an issue or a response and
        does not by itself settle any completion obligation.
        """
        return await self._submit_one(port, payload, fields)

    async def offer(self, port, payload=None, **fields):
        return await self.submit(port, payload, **fields)

    async def submit_pair(self, payload_0=None, payload_1=None, **fields):
        """Offer two payloads on the same edge and return one result per port."""
        merged = dict(fields)
        merged.update(self._enq_plan(0, dict(payload_0 or {})))
        merged.update(self._enq_plan(1, dict(payload_1 or {})))
        snapshot = await self.cycle(self._validate_plan(merged))
        results = []
        for port, payload in ((0, payload_0 or {}), (1, payload_1 or {})):
            identity = identity_from_enq(snapshot.fields, port)
            accepted = bool(int(snapshot.fields.get("flush_valid", 0)) == 0) and (
                self.model.find(identity) is not None
            )
            results.append(
                OfferResult(
                    port=port,
                    identity=identity,
                    accepted=accepted,
                    snapshot=snapshot,
                )
            )
        return tuple(results)

    async def offer_pair(self, payload_0=None, payload_1=None, **fields):
        merged = dict(fields)
        merged.update(self._enq_plan(0, dict(payload_0 or {})))
        merged.update(self._enq_plan(1, dict(payload_1 or {})))
        return await self.cycle(self._validate_plan(merged))

    async def wakeup(self, category, index=0, pdest=0, delay=0):
        if category == "vl":
            plan = {"wakeup_vl_wen": 1, "wakeup_vl_pdest": pdest}
        else:
            limit = {"gp": 9, "fp": 7, "v0": 7, "vp": 7}.get(category)
            if limit is None:
                raise ContractError(f"unknown wakeup category {category!r}")
            if not 0 <= index < limit:
                raise ContractError(
                    f"{category} wakeup index {index} outside 0..{limit - 1}"
                )
            plan = {
                f"wakeup_{category}_{index}_wen": 1,
                f"wakeup_{category}_{index}_pdest": pdest,
            }
            if category in ("fp", "vp"):
                plan[f"wakeup_{category}_{index}_delay"] = delay
        return await self.cycle(self._validate_plan(plan))

    async def response(self, timer, success=True):
        """Drive one is0/is1 response for an issued entry at that timer."""
        if timer not in (0, 1):
            raise ContractError(f"invalid response timer {timer}")
        if success not in (True, False, 0, 1):
            raise ContractError(f"invalid response kind success={success!r}")
        plan = {f"resp_is{timer}_{'success' if success else 'fail'}": 1}
        return await self.cycle(self._validate_plan(plan))

    async def respond(self, timer, success=True):
        """Semantic alias: completion only settles a matching issued entry."""
        return await self.response(timer, success=success)

    async def flush(self, level=0, robIdx_flag=0, robIdx_value=0, isFormer=0):
        plan = {
            "flush_valid": 1,
            "flush_level": level,
            "flush_robIdx_flag": robIdx_flag,
            "flush_robIdx_value": robIdx_value,
            "flush_robIdx_isFormer": isFormer,
        }
        return await self.cycle(self._validate_plan(plan))

    async def busy_read(self, vp=None, v0=None):
        plan = {}
        if vp is not None:
            plan["busy_read_vp"] = vp
        if v0 is not None:
            plan["busy_read_v0"] = v0
        if not plan:
            raise ContractError("busy_read requires at least one of vp or v0")
        return await self.cycle(self._validate_plan(plan))

    async def idle(self, cycles: int = 1):
        result = []
        for _ in range(cycles):
            result.append(await self._wait_snapshot())
        return result

    async def finish(self, require_empty: bool = False, observe_cycles: int = 0):
        if observe_cycles:
            await self.idle(observe_cycles)
        return self.model.finish(require_empty=require_empty)

    @property
    def last_snapshot(self):
        return self.snapshots[-1] if self.snapshots else None

    def outstanding(self):
        """Identities accepted but not yet completed or cancelled."""
        return tuple(sorted(self.model.ledger.outstanding))

    def summary(self):
        return {
            "ledger": {
                "offered": self.model.ledger.offered,
                "accepted": self.model.ledger.accepted,
                "rejected": self.model.ledger.rejected,
                "completed": self.model.ledger.completed,
                "cancelled": self.model.ledger.cancelled,
                "issued": self.model.ledger.issued,
                "outstanding": len(self.model.ledger.outstanding),
            },
            "model": self.model.summary(),
        }


__all__ = [
    "BundleContractError",
    "CheckerError",
    "ClaimRegistry",
    "ContractError",
    "CycleSnapshot",
    "IDLE_OWNER",
    "IssueQueueDriver",
    "IssueQueueMonitor",
    "IssueQueueVialuBundle",
    "IssueQueueVialuEnv",
    "OfferResult",
    "OwnershipError",
    "PORT_FIELDS",
    "PortField",
]
