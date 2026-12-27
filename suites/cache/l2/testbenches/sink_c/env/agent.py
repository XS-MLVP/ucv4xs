"""Transaction-level SinkC environment and its single observation consumer."""

import asyncio
from dataclasses import replace

from .checker import SinkCChecker
from .coverage_snapshot import Edge, Window
from .transactions import CBeat, MshrLevel, Offer, Refill, Task, TransactionProgress, validate_uid


_UNCHANGED = object()


class SinkCEnv:
    def __init__(self, driver, monitor, scoreboard):
        self._driver = driver
        self._monitor = monitor
        self._checker = SinkCChecker(scoreboard)
        self._active = self._busy = self._finished = False
        self._failure = None
        self._edges = []
        self._coverage = None

    def _check_active(self):
        if not self._active or self._busy or self._finished or self._failure is not None:
            raise RuntimeError("SinkC session must be active, healthy and idle")

    async def cycle(self, *, offer: Offer | None = None, task_ready: bool = False,
                    selected: Task | None = None, mshr: MshrLevel | None = None,
                    refill: Refill | None = None, post_mshr=_UNCHANGED,
                    idle_c: CBeat | None = None) -> Edge:
        """Drive and check one rising edge of a leaf-candidate schedule.

        ``offer`` requests a drive, and ``Offer.accepted`` is the planned C
        handshake, not flow control. ``selected`` and ``refill`` are expected
        responses, never driven. Use ``progress`` for checked UID evidence.
        ``idle_c`` sets inactive payload bits for a bubble or a ready-only probe.
        """
        self._check_active()
        for value, cls in ((offer, Offer), (selected, Task), (refill, Refill),
                           (mshr, MshrLevel), (idle_c, CBeat)):
            if value is not None and not isinstance(value, cls):
                raise TypeError(f"cycle plan expected {cls.__name__}")
        if type(task_ready) is not bool:
            raise TypeError("task_ready must be boolean")
        if post_mshr is not _UNCHANGED and post_mshr is not None and not isinstance(post_mshr, MshrLevel):
            raise TypeError("post_mshr must be a MshrLevel or None")
        if offer is not None and idle_c is not None:
            raise ValueError("idle C image and valid C offer are mutually exclusive")
        expected = self._checker.prepare(len(self._edges) + 1, offer=offer, selected=selected,
                                         task_ready=task_ready, mshr=mshr, refill=refill)
        return await self._cycle(offer, task_ready, selected, mshr, expected, post_mshr,
                                 reset=False, idle_c=idle_c)

    def progress(self, uid: str, *, generation: int | None = None) -> TransactionProgress:
        """Return immutable checked evidence; unknown UID/generation raises KeyError."""
        validate_uid(uid)
        if generation is None:
            generation = self._checker.generation
        if type(generation) is not int or generation < 0:
            raise ValueError("generation must be a nonnegative integer")
        return self._checker.progress(uid, generation)

    async def reset(self) -> Edge:
        """Assert quiet reset between rises and start a new local generation."""
        self._check_active()
        return await self._cycle(None, False, None, None, None, _UNCHANGED, reset=True)

    async def _cycle(self, offer, task_ready, selected, mshr, expected, post_mshr, *, reset, idle_c=None):
        self._busy = True
        cycle = len(self._edges) + 1
        try:
            async with asyncio.timeout(3):
                falling = await self._monitor.falling()
                driven = await self._driver.send(offer=offer, task_ready=task_ready, mshr=mshr,
                                                 reset=reset, idle_c=idle_c)
                pre_event, pre, slot2_pre = await self._monitor.settled()
                self._checker.check_drive_stable(pre, driven, cycle, None, "drive.N-")
                if reset:
                    self._checker.reset(pre, cycle)
                rise, edge = await self._monitor.edge(cycle, falling, pre_event, pre, slot2_pre)
                self._checker.check_drive_stable(edge.post, driven, cycle, None, "drive.N+")
                if post_mshr is not _UNCHANGED:
                    changed = self._driver.change_mshr(post_mshr)
                    event, image, _ = await self._monitor.settled()
                    if event.tick != rise.tick or image["clock"] != 1:
                        raise AssertionError(f"edge {cycle}: MSHR resample crossed a clock transition")
                    self._checker.check_drive_stable(image, driven | changed, cycle, None, "drive.M.resample")
                    edge = replace(edge, post_mshr_change=image)
                if reset:
                    self._checker.reset(edge.post, cycle)
                    self._checker.cancel()
                else:
                    self._checker.observe(edge, offer=offer, selected=selected, expected=expected)
                self._edges.append(edge)
                return edge
        except BaseException as error:
            self._failure = error
            raise
        finally:
            self._busy = False

    def sample_coverage(self, scenario, *, first=1, focus, prior=None, follow=None, **context):
        """Classify a checked window using 1-based cycles for first/last-related edges.

        Pair arguments in context retain Window's zero-based relative indexes.
        """
        self._check_active()
        if not 1 <= first <= focus <= len(self._edges):
            raise ValueError("coverage window must refer to checked edges")
        return self._coverage.consume(scenario, Window(
            tuple(self._edges[first - 1:]), focus=focus - first,
            prior=None if prior is None else prior - first,
            follow=None if follow is None else follow - first,
            **context,
        ))

    def coverage_reports(self):
        return self._coverage.reports()

    def finish(self, *, observe_cycles: int = 1):
        """Require a drained ledger and a checked quiet tail without advancing time."""
        self._check_active()
        if type(observe_cycles) is not int or observe_cycles < 1:
            raise ValueError("observe_cycles must be a positive integer")
        try:
            self._checker.finish(observe_cycles=observe_cycles)
        except AssertionError as error:
            self._failure = error
            raise
        self._finished = True
