"""Immutable leaf transactions. UIDs are (reset epoch, source, generation)."""

from dataclasses import dataclass

from suites.cache.l2.testbenches.request_buffer.coverage import Feedback, PipelineTask, Task

UID = tuple[int, int, int]
QUIET = Feedback(False, 0, 0, 0, 0, False, False, False, False, False,
                 False, 0, False, False)


@dataclass(frozen=True)
class Request:
    """SinkA task payload. Set, tag and sourceId must be supplied explicitly."""

    set: int
    tag: int
    sourceId: int
    off: int = 0
    alias: int = 0
    vaddr: int = 0
    opcode: int = 4
    param: int = 0
    size: int = 6
    corrupt: int = 0
    fromL2pft: int = 0
    needHint: int = 0
    cdpPfDepth: int = 0
    reqSource: int = 0
    isKeyword: int = 0

    def task(self, uid: UID):
        return Task(uid, self.set, self.tag, self.opcode)


@dataclass(frozen=True)
class Response:
    """The first ordinary presentation of a UID, frozen at its sampling edge."""

    uid: UID
    cycle: int
    payload: Request
    transferred: bool


@dataclass(frozen=True)
class Window:
    """Complete stimulus for one edge. A request asserts ingress valid."""

    request: Request | None = None
    ready: bool = True
    feedback: tuple[Feedback, ...] = (QUIET,) * 16
    blocks: tuple[bool, bool] = (False, False)
    pipes: tuple[bool, bool] = (False, False)
    s1: int | None = None
    s2: PipelineTask | None = None
    reset: bool = False
    # Explicit payload for the invalid ingress window, e.g. to test the mirror.
    idle_payload: Request | None = None
    idle_s1_set: int = 0
    idle_s2: PipelineTask = PipelineTask(0, 0, False)


@dataclass(frozen=True)
class Expect:
    """Independent expectations for this edge, including same-edge events."""

    # None leaves timing unspecified. False explicitly forbids the event.
    accept: bool | None = None
    output: bool | None = None
    target: UID | None = None
    merge_mask: int = 0
    duplicate_hint: UID | None = None
    duplicate_mshr: int | None = None
    # Additional consumed fields require an independent case-specific basis.
    metadata: tuple[tuple[str, int], ...] = ()
    release: tuple[int, ...] = ()
    blocked: tuple[UID, ...] = ()
