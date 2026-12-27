"""Plan local RequestArb obligations for public-9b0eeb0a5 / DefaultConfig.

Applies only to the RequestArb leaf interface in
docs/spec/design/request_arb.md. This derive-mode project has no independent
input contract, so the P-* scheduling rules are inferred characterization,
not confirmed correctness. Input identity is the stimulus-owned UID; the unit
is one frozen 98-field unsigned Task per offer, accept and s2 handoff, with
address fields and mshrId treated as payload rather than identity. The caller
fixes accepted sources and MSHR emission before sampling, and the checker
compares against that input history without deriving expected values from DUT
actuals.

State covers waiting offers, one local pre-edge MSHR slot and explicit reset
cancellation. Slot history preserves the old UID across a same-edge exchange.
Completion is local to the s2 handoff; producer legality and parent consumption
remain OPEN. See CK-PIPE-CAPTURE, CK-MSHR, CK-RESET and the verification spec's
independent oracle section.
"""

from collections.abc import Hashable, Mapping

from suites.cache.l2.testbenches.request_arb.transactions import ExpectedCycle, ExpectedSidebands, Task


_SOURCES = frozenset({"A", "B", "C", "M"})


class RequestArbModel:
    """Turn a declared edge plan into obligations for the existing checker."""

    def __init__(self):
        self._seen_uids: set[Hashable] = set()
        self._waiting: dict[str, Task] = {}
        self._mshr: Task | None = None

    def offer(self, source: str, task: Task) -> None:
        """Record the same immutable input Task the scenario presents to the agent."""
        if not isinstance(source, str) or source not in _SOURCES:
            raise ValueError(f"unknown RequestArb source: {source!r}")
        if not isinstance(task, Task):
            raise TypeError("offer requires a Task")
        if task.uid in self._seen_uids:
            raise ValueError(f"UID already planned: {task.uid!r}")
        if source in self._waiting:
            raise ValueError(f"source already has a waiting offer: {source}")
        self._seen_uids.add(task.uid)
        self._waiting[source] = task

    def edge(
        self,
        *,
        accepted: Mapping[str, Hashable] | None = None,
        emit_mshr: bool = False,
        directory_fire: bool | None = None,
        directory: Mapping[str, int] | None = None,
        refill_id: int | None = None,
        release_id: int | None = None,
        check_buffers: bool = False,
        sidebands: ExpectedSidebands | None = None,
    ) -> ExpectedCycle:
        """Commit one non-reset rising edge before calling agent.edge.

        accepted lists pre-edge handshakes by planned source and UID. A Sink
        handshake requires its local post-edge handoff at this edge. emit_mshr
        commits the pre-edge MSHR item to the pre-edge hint and post-edge
        handoff. Directory and buffer values come from the scenario's fixed
        expectations. The checker resolves payloads from the original offers
        and compares the actual events in their corresponding phases.
        """
        if accepted is not None and not isinstance(accepted, Mapping):
            raise TypeError("accepted requires a source-to-UID mapping")
        if not isinstance(emit_mshr, bool):
            raise TypeError("emit_mshr requires a bool")
        if not isinstance(check_buffers, bool):
            raise TypeError("check_buffers requires a bool")

        accepted_tasks = {}
        for source, uid in (() if accepted is None else accepted.items()):
            task = self._waiting.get(source)
            if task is None or task.uid != uid:
                raise ValueError(f"acceptance does not match waiting UID for {source!r}: {uid!r}")
            accepted_tasks[source] = task

        sinks = [task for source, task in accepted_tasks.items() if source != "M"]
        if len(sinks) > 1 or (sinks and emit_mshr):
            raise ValueError("edge plans more than one local handoff")

        old_mshr = self._mshr
        new_mshr = accepted_tasks.get("M")
        if emit_mshr and old_mshr is None:
            raise ValueError("no prior MSHR acceptance to emit")
        if new_mshr is not None and old_mshr is not None and not emit_mshr:
            raise ValueError("cannot accept a new MSHR while the old UID is pending")
        emitted = old_mshr if emit_mshr else next(iter(sinks), None)

        expected = ExpectedCycle(
            accepted=frozenset(accepted_tasks),
            emitted=emitted.uid if emitted is not None else None,
            directory_fire=directory_fire,
            directory=directory,
            refill_id=refill_id,
            release_id=release_id,
            check_buffers=check_buffers or refill_id is not None or release_id is not None,
            sidebands=sidebands,
        )
        # Commit only after every obligation validates, retaining the old item
        # for this edge even when a new one is accepted at the same edge.
        for source in accepted_tasks:
            del self._waiting[source]
        if emit_mshr or new_mshr is not None:
            self._mshr = new_mshr
        return expected

    def reset(self) -> None:
        """Cancel local outstanding plans at the separately observed reset."""
        self._waiting.clear()
        self._mshr = None

    def finish(self) -> None:
        """Require no debt at the scenario's declared edge bound."""
        if self._waiting:
            raise AssertionError(f"unaccepted planned UIDs: {[task.uid for task in self._waiting.values()]}")
        if self._mshr is not None:
            raise AssertionError(f"uncompleted planned MSHR UID: {self._mshr.uid!r}")
