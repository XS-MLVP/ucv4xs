"""Functional coverage for VecExcpDataMergeModule.

The definitions intentionally describe observable DUT events, not planned test
names.  The environment samples each group only after the corresponding
observed transaction or window has been checked by the independent oracle.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


RESET_DEF = CoverGroupDef(
    "reset_behavior",
    (
        CoverPointDef(
            "quiet",
            {"quiet": Bin.values(1)},
            description="[CK-RESET] idle read/write outputs and busy observed after reset release",
        ),
    ),
)

TRIGGER_DEF = CoverGroupDef(
    "trigger_behavior",
    (
        CoverPointDef(
            "transactions",
            {"single": Bin.values(1)},
            description="[CK-TRIGGER] one accepted exception transaction completed for one trigger",
        ),
    ),
)

MAPPING_DEF = CoverGroupDef(
    "mapping_behavior",
    (
        CoverPointDef(
            "layout",
            {
                "normal": Bin.values("normal"),
                "segment": Bin.values("segment"),
                "whole": Bin.values("whole"),
                "mask": Bin.values("mask"),
                "stride": Bin.values("stride"),
                "indexed": Bin.values("indexed"),
            },
            description="[CK-MAP] observed legal mapping class with checked addresses",
        ),
    ),
)

PARTIAL_MERGE_DEF = CoverGroupDef(
    "partial_merge_behavior",
    (
        CoverPointDef(
            "scope",
            {
                "element_boundary": Bin.values("element_boundary"),
                "register_boundary": Bin.values("register_boundary"),
            },
            description="[CK-ARCH-PARTIAL] observed element and register partial-write boundaries",
        ),
    ),
)

BYTE_MERGE_DEF = CoverGroupDef(
    "byte_merge_behavior",
    (
        CoverPointDef(
            "eew",
            {
                "e8": Bin.values(0),
                "e16": Bin.values(1),
                "e32": Bin.values(2),
                "e64": Bin.values(3),
            },
            description="[CK-BYTE-MERGE] observed effective element width for a checked merge",
        ),
        CoverPointDef(
            "offset_class",
            {
                "zero": Bin.values("zero"),
                "partial": Bin.values("partial"),
            },
            description="[CK-BYTE-MERGE] observed zero or non-zero partial byte offset",
        ),
    ),
)

INDEXED_REMAP_DEF = CoverGroupDef(
    "indexed_remap_behavior",
    (
        CoverPointDef(
            "delta",
            {
                "equal": Bin.values("equal"),
                "plus1": Bin.values("plus1"),
                "plus2": Bin.values("plus2"),
            },
            description="[CK-REMAP] observed ivemul-dvemul remap class with checked addresses",
        ),
    ),
)

READ_DEF = CoverGroupDef(
    "read_behavior",
    (
        CoverPointDef(
            "request",
            {
                "merge_pair": Bin.values("merge_pair"),
                "move_old": Bin.values("move_old"),
            },
            description="[CK-READ] observed old/new merge read pair or old-only move read",
        ),
        CoverPointDef(
            "isv0",
            {
                "clear": Bin.values(0),
                "set": Bin.values(1),
            },
            description="[CK-READ] observed exported isV0 on the logical-zero lane",
        ),
    ),
)

WRITE_DEF = CoverGroupDef(
    "write_behavior",
    (
        CoverPointDef(
            "kind",
            {
                "merged": Bin.values("merged"),
                "old": Bin.values("old"),
            },
            description="[CK-WRITE] observed checked merged or old-only writeback",
        ),
        CoverPointDef(
            "exact_once",
            {"exact_once": Bin.values(1)},
            description="[CK-WRITE] each checked destination address was written once",
        ),
    ),
)

BUSY_DEF = CoverGroupDef(
    "busy_completion_behavior",
    (
        CoverPointDef(
            "completion",
            {"bounded": Bin.values(1)},
            description="[CK-BUSY-COMPLETE] observed busy assertion and bounded completion to idle",
        ),
    ),
)

SPURIOUS_DEF = CoverGroupDef(
    "spurious_side_effect_behavior",
    (
        CoverPointDef(
            "window",
            {
                "idle_quiet": Bin.values("idle_quiet"),
                "active_clean": Bin.values("active_clean"),
                "post_quiet": Bin.values("post_quiet"),
            },
            description="[CK-NO-SPURIOUS] observed quiet idle, active-only, and post-completion windows",
        ),
    ),
)


class FunctionalCoverage:
    """Instantiate and sample the formal coverage groups for one environment."""

    def __init__(self, prefix: str = "vecexcp"):
        self.reset = RESET_DEF.instantiate(f"{prefix}.reset")
        self.trigger = TRIGGER_DEF.instantiate(f"{prefix}.trigger")
        self.mapping = MAPPING_DEF.instantiate(f"{prefix}.mapping")
        self.partial_merge = PARTIAL_MERGE_DEF.instantiate(f"{prefix}.partial_merge")
        self.byte_merge = BYTE_MERGE_DEF.instantiate(f"{prefix}.byte_merge")
        self.indexed_remap = INDEXED_REMAP_DEF.instantiate(f"{prefix}.indexed_remap")
        self.read = READ_DEF.instantiate(f"{prefix}.read")
        self.write = WRITE_DEF.instantiate(f"{prefix}.write")
        self.busy = BUSY_DEF.instantiate(f"{prefix}.busy")
        self.spurious = SPURIOUS_DEF.instantiate(f"{prefix}.spurious")

    def sample_reset(self, quiet: bool) -> None:
        self.reset.sample({"quiet": int(bool(quiet))})

    def sample_trigger(self, transactions: int) -> None:
        self.trigger.sample({"transactions": int(transactions)})

    def sample_mapping(self, layout: str) -> None:
        self.mapping.sample({"layout": layout})

    def sample_partial_merge(self, scope: str) -> None:
        self.partial_merge.sample({"scope": scope})

    def sample_byte_merge(self, eew: int, offset_class: str) -> None:
        self.byte_merge.sample({"eew": int(eew), "offset_class": offset_class})

    def sample_indexed_remap(self, delta: str) -> None:
        self.indexed_remap.sample({"delta": delta})

    def sample_read(self, request: str, isv0: bool) -> None:
        self.read.sample({"request": request, "isv0": int(bool(isv0))})

    def sample_write(self, kind: str) -> None:
        self.write.sample({"kind": kind, "exact_once": 1})

    def sample_busy_complete(self) -> None:
        self.busy.sample({"completion": 1})

    def sample_spurious(self, window: str) -> None:
        self.spurious.sample({"window": window})
