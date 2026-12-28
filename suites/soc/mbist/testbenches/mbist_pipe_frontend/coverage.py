"""Functional coverage definitions for MbistPipeFrontend.

The groups mirror the design behavior groups. Sampling is performed from
immutable pin snapshots on the rising edge by the environment/checker, so a
coverage hit records an observed DUT state rather than merely a planned test.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


RESET_GROUP = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_control",
            {"cleared": Bin.values(0)},
            source="reset_control",
            description="[CK-RESET-CONTROL] reset was observed with captured output control cleared",
        ),
        CoverPointDef(
            "reset_return",
            {"suppressed": Bin.values(0), "fresh_after_reset": Bin.values(1)},
            source="reset_return",
            description="[CK-RESET-RESPONSE] reset-time return was suppressed or followed by a fresh response",
        ),
    ),
    description="[CK-RESET-CONTROL, CK-RESET-RESPONSE] reset control and return behavior",
)

SELECT_GROUP = CoverGroupDef(
    "selection",
    (
        CoverPointDef(
            "array_domain",
            {
                "pipeline": Bin.values(0),
                "direct_sram": Bin.values(1),
                "invalid": Bin.values(2),
                "all": Bin.values(3),
            },
            source="array_domain",
            description="[CK-ARRAY-ACCEPT, CK-INVALID-ARRAY, CK-ALL-BROADCAST] submitted array/domain class",
        ),
        CoverPointDef(
            "selector_case",
            {
                "single_legal": Bin.values(0),
                "single_invalid": Bin.values(1),
                "all_only": Bin.values(2),
                "all_with_req": Bin.values(3),
            },
            source="selector_case",
            description="[CK-ARRAY-ACCEPT, CK-INVALID-ARRAY, CK-ALL-BROADCAST] selected request control case",
        ),
    ),
    description="[CK-ARRAY-ACCEPT, CK-INVALID-ARRAY, CK-ALL-BROADCAST] array selection and global select",
)

ROUTE_GROUP = CoverGroupDef(
    "route",
    (
        CoverPointDef(
            "pipeline_target",
            {
                "pipeline_0": Bin.values(0),
                "pipeline_1": Bin.values(1),
                "pipeline_2": Bin.values(2),
                "pipeline_3": Bin.values(3),
                "pipeline_4": Bin.values(4),
                "pipeline_5": Bin.values(5),
                "pipeline_6": Bin.values(6),
                "pipeline_7": Bin.values(7),
                "pipeline_8": Bin.values(8),
                "pipeline_9": Bin.values(9),
                "pipeline_10": Bin.values(10),
                "pipeline_11": Bin.values(11),
                "pipeline_12": Bin.values(12),
                "pipeline_13": Bin.values(13),
                "pipeline_14": Bin.values(14),
            },
            source="pipeline_target",
            iff=Iff.equals("route_kind", "pipeline"),
            description="[CK-PIPELINE-ROUTE] observed downstream pipeline target",
        ),
        CoverPointDef(
            "sram_target",
            {
                "sram_0": Bin.values(0),
                "sram_1": Bin.values(1),
                "sram_2": Bin.values(2),
                "sram_3": Bin.values(3),
                "sram_4": Bin.values(4),
                "sram_5": Bin.values(5),
                "sram_6": Bin.values(6),
                "sram_7": Bin.values(7),
                "sram_8": Bin.values(8),
                "sram_9": Bin.values(9),
                "sram_10": Bin.values(10),
                "sram_11": Bin.values(11),
                "sram_12": Bin.values(12),
                "sram_13": Bin.values(13),
                "sram_14": Bin.values(14),
                "sram_15": Bin.values(15),
            },
            source="sram_target",
            iff=Iff.equals("route_kind", "sram"),
            description="[CK-SRAM-ROUTE] observed downstream direct-SRAM target",
        ),
        CoverPointDef(
            "access_kind",
            {
                "read": Bin.values(1),
                "write": Bin.values(2),
                "read_write": Bin.values(3),
                "neither": Bin.values(0),
            },
            source="access_kind",
            description="[CK-ACCESS-CAPTURE] captured read/write control combination",
        ),
        CoverPointDef(
            "width_case",
            {
                "wide_32_bits": Bin.values(5),
                "wide_76_bits": Bin.values(4),
                "wide_38_bits": Bin.values(3),
                "wide_8_bits": Bin.values(2),
                "wide_2_bits": Bin.values(1),
                "wide_1_bit": Bin.values(0),
            },
            source="width_case",
            description="[CK-WIDTH-BOUNDARY] observed exported mask/width family",
        ),
    ),
    description="[CK-PIPELINE-ROUTE, CK-SRAM-ROUTE, CK-ACCESS-CAPTURE, CK-WIDTH-BOUNDARY] routed fields",
)

RESPONSE_GROUP = CoverGroupDef(
    "response",
    (
        CoverPointDef(
            "pipeline_return_target",
            {f"pipeline_{index}": Bin.values(index) for index in range(15)},
            source="pipeline_return_target",
            iff=Iff.equals("event_kind", "pipeline_return"),
            description="[CK-PIPE-RETURN] observed pipeline response source",
        ),
        CoverPointDef(
            "sram_return_target",
            {f"sram_{index}": Bin.values(index) for index in range(16)},
            source="sram_return_target",
            iff=Iff.equals("event_kind", "sram_return"),
            description="[CK-SRAM-RETURN] observed direct-SRAM response source",
        ),
        CoverPointDef(
            "ack_case",
            {
                "idle": Bin.values(0),
                "selected_ack": Bin.values(1),
                "unselected_ack_blocked": Bin.values(2),
                "all_selected_ack": Bin.values(3),
            },
            source="ack_case",
            iff=Iff.equals("event_kind", "ack"),
            description="[CK-ACK-COMPLETION] observed completion source and isolation case",
        ),
        CoverPointDef(
            "response_phase",
            {
                "same_cycle": Bin.values(0),
                "next_cycle": Bin.values(1),
                "two_cycle": Bin.values(2),
                "back_to_back": Bin.values(3),
            },
            source="response_phase",
            iff=Iff.equals("event_kind", "response_phase"),
            description="[CK-RESPONSE-PHASE] observed request-to-response phase",
        ),
    ),
    description="[CK-PIPE-RETURN, CK-SRAM-RETURN, CK-ACK-COMPLETION, CK-RESPONSE-PHASE] response and completion",
)

STREAM_GROUP = CoverGroupDef(
    "stream",
    (
        CoverPointDef(
            "stream_case",
            {
                "hold_under_backpressure": Bin.values(0),
                "resume_after_ack": Bin.values(1),
                "back_to_back": Bin.values(2),
            },
            source="stream_case",
            description="[CK-BACKPRESSURE] observed request hold, resume, or back-to-back case",
        ),
    ),
    description="[CK-BACKPRESSURE] request continuity and backpressure",
)

RESET_COVERAGE = RESET_GROUP.instantiate("mbistpipefrontend.reset")
SELECT_COVERAGE = SELECT_GROUP.instantiate("mbistpipefrontend.selection")
ROUTE_COVERAGE = ROUTE_GROUP.instantiate("mbistpipefrontend.route")
RESPONSE_COVERAGE = RESPONSE_GROUP.instantiate("mbistpipefrontend.response")
STREAM_COVERAGE = STREAM_GROUP.instantiate("mbistpipefrontend.stream")


def sample_reset_event(*, reset_control: int, reset_return: int) -> None:
    """Sample one observed reset control/return classification."""
    RESET_COVERAGE.sample(
        {"reset_control": reset_control, "reset_return": reset_return}
    )


def sample_selection_event(*, array_domain: int, selector_case: int) -> None:
    """Sample one observed selection-domain/control classification."""
    SELECT_COVERAGE.sample(
        {"array_domain": array_domain, "selector_case": selector_case}
    )


def sample_route_event(
    *,
    route_kind: str,
    pipeline_target: int = 0,
    sram_target: int = 0,
    access_kind: int,
    width_case: int,
) -> None:
    """Sample one routed transaction; route_kind gates the target-source points."""
    if route_kind not in {"pipeline", "sram"}:
        raise ValueError(f"unsupported route_kind: {route_kind}")
    ROUTE_COVERAGE.sample(
        {
            "route_kind": route_kind,
            "pipeline_target": pipeline_target,
            "sram_target": sram_target,
            "access_kind": access_kind,
            "width_case": width_case,
        }
    )


def sample_pipeline_return_event(*, pipeline_target: int) -> None:
    """Sample a completed pipeline response source."""
    RESPONSE_COVERAGE.sample(
        {
            "event_kind": "pipeline_return",
            "pipeline_return_target": pipeline_target,
            "sram_return_target": 0,
            "ack_case": 0,
            "response_phase": 0,
        }
    )


def sample_sram_return_event(*, sram_target: int) -> None:
    """Sample a completed direct-SRAM response source."""
    RESPONSE_COVERAGE.sample(
        {
            "event_kind": "sram_return",
            "pipeline_return_target": 0,
            "sram_return_target": sram_target,
            "ack_case": 0,
            "response_phase": 0,
        }
    )


def sample_ack_event(*, ack_case: int) -> None:
    """Sample an observed selected/unselected completion classification."""
    RESPONSE_COVERAGE.sample(
        {
            "event_kind": "ack",
            "pipeline_return_target": 0,
            "sram_return_target": 0,
            "ack_case": ack_case,
            "response_phase": 0,
        }
    )


def sample_response_phase_event(*, response_phase: int) -> None:
    """Sample an observed request-to-response phase classification."""
    RESPONSE_COVERAGE.sample(
        {
            "event_kind": "response_phase",
            "pipeline_return_target": 0,
            "sram_return_target": 0,
            "ack_case": 0,
            "response_phase": response_phase,
        }
    )


def sample_stream_event(*, stream_case: int) -> None:
    """Sample one observed backpressure or continuity classification."""
    STREAM_COVERAGE.sample({"stream_case": stream_case})


FUNCTIONAL_COVERAGES = (
    RESET_COVERAGE,
    SELECT_COVERAGE,
    ROUTE_COVERAGE,
    RESPONSE_COVERAGE,
    STREAM_COVERAGE,
)
