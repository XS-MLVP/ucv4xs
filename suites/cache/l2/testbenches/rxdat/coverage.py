"""RXDAT functional coverage definitions and stable-snapshot sampling.

Coverage records describe observations and independent comparisons separately. They do
not grant protocol legality or parent-level acceptance/completion credit.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from ucv.runtime import historical_path
from types import MappingProxyType
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import Iff

from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, WindowObservation


# CP identifiers are embedded in every point description so coverage reports remain
# traceable to the verification contract.
def _checkpoint_point(
    name: str, bins: Mapping[str, Any], *, description: str | None = None,
) -> CoverPointDef:
    return CoverPointDef(name, bins, iff=Iff(f"enabled.{name}"), description=description or name)


G_BEAT = CoverGroupDef(
    "G-BEAT",
    (
        _checkpoint_point("CP-CHI-LINE", {"low_half": Bin.values(0), "high_half": Bin.values(2)}),
        _checkpoint_point("CP-ENDPOINT-DOMAIN", {"authorized": Bin.values(1), "open": Bin.values(0)}),
        _checkpoint_point("CP-COMB", {"stable_snapshot": Bin.values(1)}),
        _checkpoint_point("CP-BEAT", {"00": Bin.values(0), "10": Bin.values(2)}),
        _checkpoint_point("CP-DATID-DIAG", {"01": Bin.values(1), "11": Bin.values(3)}),
        _checkpoint_point("CP-VALID-SNAPSHOT", {
            "idle": Bin.values(0), "write_only": Bin.values(2), "both_valid": Bin.values(3),
        }),
        _checkpoint_point("CP-PARENT-ACCEPT", {"accepted": Bin.values(1)}),
        _checkpoint_point("CP-PARENT-RESP", {"completed": Bin.values(1)}),
        _checkpoint_point("X-BEAT-POSITION-VALID", {
            "low_both_valid": Bin.values(0b0011),
            "high_both_valid": Bin.values(0b1011),
        }),
    ),
)

G_META = CoverGroupDef(
    "G-META",
    (
        _checkpoint_point("CP-PORT-SHAPE", {"matched": Bin.values(1)}),
        _checkpoint_point("CP-TXN-SLICE", {"low_index": Bin.values(1)}),
        _checkpoint_point("CP-ID-CONTRACT", {"proven": Bin.values(1)}),
        _checkpoint_point("CP-META", {"response_fields": Bin.values(1)}),
        _checkpoint_point("CP-WIDTH-CONTRACT", {"proven": Bin.values(1)}),
    ),
)

G_CHECK = CoverGroupDef(
    "G-CHECK",
    (
        _checkpoint_point("CP-CHI-DATACHECK", {"applicable_clean": Bin.values(0), "applicable_error": Bin.values(1)}),
        _checkpoint_point("CP-CHI-POISON", {"applicable_clear": Bin.values(0), "applicable_marked": Bin.values(1)}),
        _checkpoint_point("CP-CHI-RESPERR", {"OK": Bin.values(0), "EXOK": Bin.values(1), "DERR": Bin.values(2), "NDERR": Bin.values(3)}),
        _checkpoint_point(
            "RESPERR-DIAG",
            {f"code_{code:02b}": Bin.values(code) for code in range(4)},
            description="CP-CHI-RESPERR / S-RESPERR-DIAG: leaf encoding",
        ),
        _checkpoint_point("CP-CHECK-PINS", {
            "structural_checked": Bin.values(1),
            "clean_control": Bin.values(0),
        }),
        _checkpoint_point(
            "CHECK-PIN-POSITION",
            {
                **{f"check_byte_{index}": Bin.values(index) for index in range(32)},
                **{f"poison_region_{index}": Bin.values(32 + index) for index in range(4)},
            },
            description="CP-CHECK-PINS / S-CHECK-PINS: isolated input probe position",
        ),
        _checkpoint_point("CP-CHECK-BINDING", {"proven": Bin.values(1)}),
        _checkpoint_point("CP-CORRUPT", {"clear": Bin.values(0), "set": Bin.values(1)}),
        _checkpoint_point("CP-CORRUPT-CONTRACT", {"proven": Bin.values(1)}),
        _checkpoint_point("X-CORRUPT-APPLICABLE-SOURCES", {
            "clean": Bin.values(0),
            "check_only": Bin.values(1),
            "poison_only": Bin.values(2),
            "check_and_poison": Bin.values(3),
        }),
    ),
)

G_REFILL = CoverGroupDef(
    "G-REFILL",
    (
        _checkpoint_point("CP-REFILL", {"low_mask": Bin.values(1), "high_mask": Bin.values(2), "zero_mask": Bin.values(0)}),
        _checkpoint_point("CP-PARENT-WRITE", {"written": Bin.values(1)}),
        _checkpoint_point("CP-PARENT-ZERO", {"accepted": Bin.values(1)}),
        _checkpoint_point("X-REFILL-DATID-MASK", {
            "low_half": Bin.values(0b0001),
            "high_half": Bin.values(0b1010),
            "zero_mask_diag": Bin.values(0b0100),
            "ones_mask_diag": Bin.values(0b1100),
        }),
    ),
)

FORMAL_GROUPS = (G_BEAT, G_META, G_CHECK, G_REFILL)
_POINT_NAMES = {group.name: tuple(point.name for point in group.points) for group in FORMAL_GROUPS}

# One row per design checkpoint. These bindings are an implementation map for the
# later Monitor/Execution path, not evidence that the case has run or passed.
CHECKPOINT_BINDINGS = {
    "CP-CHI-LINE": ("G-BEAT", "S-LINE-POS", "data, dataID", "inputs/docs/rxdat-chi-eb.md#L10-L11", "source-byte position comparison; parent completion remains open"),
    "CP-ENDPOINT-DOMAIN": ("G-BEAT", "S-ENDPOINT-DOMAIN", "opcode, respErr, dataID, txnID, order", "endpoint producer/configuration unavailable", "authorization and emission evidence remain OPEN-001"),
    "CP-CHI-DATACHECK": ("G-CHECK", "S-CHI-DATACHECK", "data, dataCheck, respErr", "inputs/docs/rxdat-chi-eb.md#L12-L14", "independent odd-parity expectation when enabled and non-error"),
    "CP-CHI-POISON": ("G-CHECK", "S-CHI-POISON", "data, poison, respErr", "inputs/docs/rxdat-chi-eb.md#L13-L14", "per-eight-byte region expectation when enabled and non-error"),
    "CP-CHI-RESPERR": ("G-CHECK", "S-RESPERR-OK / S-RESPERR-EXOK / S-RESPERR-DERR / S-RESPERR-NDERR", "opcode, respErr, source history", "inputs/docs/rxdat-chi-eb.md#L14", "check applicability by response class; EXOK history stays open"),
    "CP-PORT-SHAPE": ("G-META", "S-PORT-SHAPE", "declared ports and exported pins", "inputs/rtl/RXDAT.sv#L2-L29", "static/exported shape comparison"),
    "CP-COMB": ("G-BEAT", "S-COMB", "input drive step and paired stable snapshot", "ut_project/docs/spec/design/rxdat.md#L156-L163", "one settled snapshot per drive and finite termination accounting"),
    "CP-BEAT": ("G-BEAT", "S-BEAT", "dataID, response valid, refill valid, last", "ut_project/docs/spec/design/rxdat.md#L164-L171", "paired valid and payload check for 00/10"),
    "CP-DATID-DIAG": ("G-BEAT / G-REFILL", "S-DATID-DIAG", "dataID, lane valids, last, refill id/data/mask", "ut_project/docs/spec/design/rxdat.md#L172-L179", "01/11 structural-only zero-mask candidates"),
    "CP-VALID-SNAPSHOT": ("G-BEAT", "S-VALID-SNAPSHOT", "both lane valids and complete stable snapshot", "ut_project/docs/spec/design/rxdat.md#L180-L187", "per-lane expected/observed/compared counts and no extra terminal observation"),
    "CP-TXN-SLICE": ("G-META", "S-TXN-SLICE", "full input txnID and both observed low-eight-bit indexes", "ut_project/docs/spec/design/rxdat.md#L188-L195", "two lane comparisons; identity alias conclusion remains open"),
    "CP-ID-CONTRACT": ("G-META", "S-ID-CONTRACT", "full identity, allocation, consumption and release", "independent allocator/consumer contract missing", "OPEN-001; do not infer legality from aliased pins"),
    "CP-META": ("G-META", "S-META", "opcode, homeNID, dbID, resp, respErr, traceTag", "ut_project/docs/spec/design/rxdat.md#L204-L211", "compare each effective response field; invalid payload is diagnostic"),
    "CP-WIDTH-CONTRACT": ("G-META", "S-WIDTH-CONTRACT", "producer type, exported width and consumer read bits", "independent producer and consumer contracts missing", "OPEN-001; leaf shape does not prove semantic sufficiency"),
    "CP-CHECK-PINS": ("G-CHECK", "S-CHECK-PINS", "data, dataCheck, poison, corrupt, response valid", "ut_project/docs/spec/design/rxdat.md#L220-L227", "structural diagnostics; physical binding remains open"),
    "CP-CHECK-BINDING": ("G-CHECK", "S-CHECK-BINDING", "source DAT, packed byte/region, leaf pin and exported bit", "independent endpoint configuration and bit binding missing", "OPEN-001; retain protocol applicability gap"),
    "CP-CORRUPT": ("G-CHECK", "S-CORRUPT", "respErr, data, dataCheck, poison, corrupt and both valids", "ut_project/docs/spec/design/rxdat.md#L236-L243", "local OR structure comparison with DERR/NDERR shielding"),
    "CP-CORRUPT-CONTRACT": ("G-CHECK", "S-CORRUPT-CONTRACT", "corrupt, response class, consumer qualification and side effects", "independent error aggregation/priority/consumer contract missing", "OPEN-001; retain policy and priority gap"),
    "CP-REFILL": ("G-REFILL", "S-REFILL", "dataID, txnID, both data slices, beatMask, refill valid", "ut_project/docs/spec/design/rxdat.md#L252-L259", "compare both halves and mask only on refill valid"),
    "CP-PARENT-ACCEPT": ("G-BEAT", "S-PARENT-ACCEPT", "source emission, parent enable/sample, identity and reset", "Slice acceptance/reset contract missing", "OPEN-002; leaf presentation does not prove acceptance"),
    "CP-PARENT-RESP": ("G-BEAT / G-REFILL", "S-PARENT-RESP", "per-identity accept, response consume, write, completion, release", "response/MSHR completion contract missing", "OPEN-002; last alone does not prove completion"),
    "CP-PARENT-WRITE": ("G-REFILL", "S-PARENT-WRITE", "target enable, address, slot, mask and before/after storage", "refill target contract missing", "OPEN-002; leaf candidate does not prove write"),
    "CP-PARENT-ZERO": ("G-REFILL", "S-PARENT-ZERO", "zero-mask acceptance, storage, valid, occupancy, completion and error", "zero-mask legal-domain and target state contract missing", "OPEN-002; retain candidate without side-effect claim"),
}


@dataclass(frozen=True)
class RxdatLaneSnapshot:
    """One lane's values from one settled, all-lane DUT snapshot."""

    valid: int
    fields: Mapping[str, int]


@dataclass(frozen=True)
class RxdatSnapshot:
    """Immutable paired output snapshot taken after one stable input drive step."""

    stimulus_id: str
    scenario_id: str
    checkpoint_id: str
    stimulus_fields: Mapping[str, int]
    input_fields: Mapping[str, int]
    response: RxdatLaneSnapshot
    refill: RxdatLaneSnapshot


@dataclass(frozen=True)
class ProtocolApplicability:
    """Evidence references supplied by the producer or checker for this stimulus."""

    endpoint_history: str | None = None
    data_check_binding: str | None = None
    poison_binding: str | None = None
    data_check_fault_bit: int | None = None

    def __post_init__(self):
        for name in ("endpoint_history", "data_check_binding", "poison_binding"):
            reference = getattr(self, name)
            if reference is not None and (not isinstance(reference, str) or not reference.strip()):
                raise ValueError(f"{name} must be a non-empty evidence reference or None")
        bit = self.data_check_fault_bit
        if bit is not None and (type(bit) is not int or not 0 <= bit < 32):
            raise ValueError("data_check_fault_bit must name one byte in a 256-bit DAT")


@dataclass(frozen=True)
class SampleEvidence:
    """Record what was observed, compared, and submitted for bin matching."""

    stimulus_id: str
    scenario_id: str
    checkpoint_id: str
    observed_value: Any
    comparison_performed: bool
    comparison_passed: bool | None
    sampled_point: str | None
    submitted_value: int | None
    applicability: ProtocolApplicability


def instantiate_formal_groups(*, capture: bool = True) -> dict[str, Any]:
    """Create runtime groups with optional export to Toffee run evidence."""

    return {
        "G-BEAT": G_BEAT.instantiate("G-BEAT", capture=capture),
        "G-META": G_META.instantiate("G-META", capture=capture),
        "G-CHECK": G_CHECK.instantiate("G-CHECK", capture=capture),
        "G-REFILL": G_REFILL.instantiate("G-REFILL", capture=capture),
    }


def instantiate_selfcheck_group() -> Any:
    """Create an isolated local self-check group excluded from formal capture."""

    definition = CoverGroupDef(
        "rxdat.coverage_selfcheck",
        (
            CoverPointDef(
                "observed_valid",
                {"invalid": Bin.values(0), "valid": Bin.values(1)},
                description="auxiliary self-check only",
            ),
        ),
    )
    return definition.instantiate("rxdat.coverage_selfcheck", capture=False)


# A leaf sampler cannot observe these source, consumer, or integration obligations.
LEAF_UNOBSERVABLE_CHECKPOINTS = frozenset({
    "CP-ENDPOINT-DOMAIN",
    "CP-ID-CONTRACT",
    "CP-WIDTH-CONTRACT",
    "CP-CHECK-BINDING",
    "CP-CORRUPT-CONTRACT",
    "CP-PARENT-ACCEPT",
    "CP-PARENT-RESP",
    "CP-PARENT-WRITE",
    "CP-PARENT-ZERO",
})

RESPERR_SCENARIOS = (
    "S-RESPERR-OK", "S-RESPERR-EXOK", "S-RESPERR-DERR", "S-RESPERR-NDERR",
)


def _valid_pattern(snapshot: RxdatSnapshot) -> int:
    return snapshot.response.valid | (snapshot.refill.valid << 1)


def _mismatched_check_bytes(input_fields: Mapping[str, int]) -> tuple[int, ...]:
    """Classify captured input codewords by the CHI odd-parity definition."""
    data = input_fields["data"]
    check = input_fields["dataCheck"]
    return tuple(
        index for index in range(32)
        if (((data >> (8 * index)) & 0xFF).bit_count() + ((check >> index) & 1)) % 2 == 0
    )


def _derived_cross_values(
    snapshot: RxdatSnapshot,
    applicability: ProtocolApplicability,
) -> dict[str, dict[str, int]]:
    """Select the applicable tuple bins for one captured window."""
    inputs = snapshot.input_fields
    if not inputs["valid"]:
        return {}

    data_id = inputs["dataID"]
    valid_pattern = _valid_pattern(snapshot)
    selected: dict[str, dict[str, int]] = {}
    # Pack disjoint fields into a scalar so each Toffee bin denotes one tuple.
    if data_id in (0, 2) and valid_pattern == 3:
        point = "X-BEAT-POSITION-VALID"
        value = (data_id << 2) | valid_pattern
        selected.setdefault("G-BEAT", {})[point] = value

    if snapshot.refill.valid:
        mask = snapshot.refill.fields["beatMask"]
        # 01/11 are structural probes, independent of the whole-line cases.
        if data_id in (0, 2) or snapshot.scenario_id in ("S-DATID-DIAG", "S-REFILL"):
            point = "X-REFILL-DATID-MASK"
            value = (data_id << 2) | mask
            selected.setdefault("G-REFILL", {})[point] = value

    if data_id in (0, 2) and snapshot.response.valid and inputs["respErr"] in (0, 1):
        poison = inputs["poison"]
        if snapshot.scenario_id == "S-CHECK-PINS":
            # These distinguish isolated leaf input probes. The checker provides
            # the comparison result and source-to-pin binding remains OPEN.
            bad_bytes = _mismatched_check_bytes(inputs)
            position = None
            if len(bad_bytes) == 1 and not poison:
                position = bad_bytes[0]
            elif not bad_bytes and poison.bit_count() == 1:
                position = 32 + poison.bit_length() - 1
            if position is not None:
                point = "CHECK-PIN-POSITION"
                selected.setdefault("G-CHECK", {})[point] = position

        if applicability.endpoint_history and applicability.data_check_binding and applicability.poison_binding:
            point = "X-CORRUPT-APPLICABLE-SOURCES"
            value = int(bool(_mismatched_check_bytes(inputs))) | (int(bool(poison)) << 1)
            selected.setdefault("G-CHECK", {})[point] = value

    return selected


def _checkpoint_sample(
    snapshot: RxdatSnapshot,
    applicability: ProtocolApplicability,
    port_shape_matched: bool | None,
) -> tuple[str, int] | None:
    checkpoint = snapshot.checkpoint_id
    inputs = snapshot.input_fields
    response = snapshot.response
    refill = snapshot.refill
    scenario = snapshot.scenario_id

    if checkpoint in LEAF_UNOBSERVABLE_CHECKPOINTS:
        return None
    if checkpoint == "CP-PORT-SHAPE":
        # The caller obtains this via a separate exported-port inventory comparison.
        return (checkpoint, 1) if port_shape_matched is True else None
    if checkpoint == "CP-COMB":
        return checkpoint, 1
    if checkpoint == "CP-VALID-SNAPSHOT":
        return checkpoint, _valid_pattern(snapshot)
    if not inputs["valid"]:
        return None

    data_id = inputs["dataID"]
    if checkpoint in ("CP-CHI-LINE", "CP-BEAT"):
        if checkpoint == "CP-CHI-LINE" and not applicability.endpoint_history:
            return None
        if _valid_pattern(snapshot) == 3 and data_id in (0, 2):
            return checkpoint, data_id
    elif checkpoint == "CP-DATID-DIAG":
        if data_id in (1, 3) and _valid_pattern(snapshot) == 2:
            return checkpoint, data_id
    elif checkpoint == "CP-TXN-SLICE":
        if _valid_pattern(snapshot) == 3:
            return checkpoint, 1
    elif checkpoint == "CP-REFILL":
        if refill.valid:
            mask = refill.fields["beatMask"]
            if (mask == 0) == (data_id in (1, 3)):
                return checkpoint, mask
    elif data_id in (0, 2) and response.valid:
        source_code = inputs["respErr"]
        if checkpoint == "CP-META":
            return checkpoint, 1
        if checkpoint == "CP-CHI-RESPERR":
            code = response.fields["respErr"]
            if scenario == "S-RESPERR-DIAG":
                return "RESPERR-DIAG", code
            if applicability.endpoint_history and scenario == RESPERR_SCENARIOS[source_code]:
                return checkpoint, code
        elif checkpoint == "CP-CORRUPT":
            return checkpoint, response.fields["corrupt"]
        elif source_code in (0, 1):
            if checkpoint == "CP-CHECK-PINS":
                return checkpoint, response.fields["corrupt"]
            if checkpoint == "CP-CHI-DATACHECK":
                if applicability.endpoint_history and applicability.data_check_binding and not inputs["poison"]:
                    return checkpoint, int(bool(_mismatched_check_bytes(inputs)))
            if checkpoint == "CP-CHI-POISON":
                if (
                    applicability.endpoint_history
                    and applicability.data_check_binding
                    and applicability.poison_binding
                    and not _mismatched_check_bytes(inputs)
                ):
                    return checkpoint, int(bool(inputs["poison"]))
    return None


def _checkpoint_group(scenario_id: str, checkpoint_id: str) -> str:
    if not isinstance(scenario_id, str) or not isinstance(checkpoint_id, str):
        raise TypeError("scenario_id and checkpoint_id must be strings")
    try:
        group_name, scenarios, _, _, _ = CHECKPOINT_BINDINGS[checkpoint_id]
    except KeyError as exc:
        raise ValueError(f"unmapped checkpoint {checkpoint_id!r}") from exc

    supplemental_case = (checkpoint_id, scenario_id) in {
        ("CP-CHI-RESPERR", "S-RESPERR-DIAG"),
        ("CP-REFILL", "S-DATID-DIAG"),
    }
    if scenario_id not in scenarios.split(" / ") and not supplemental_case:
        raise ValueError(f"{scenario_id!r} is not bound to {checkpoint_id!r}")
    return group_name


def sample_compared_checkpoint(
    groups: Mapping[str, Any],
    snapshot: RxdatSnapshot,
    *,
    observed_value: Any,
    comparison_performed: bool,
    comparison_passed: bool | None,
    applicability: ProtocolApplicability = ProtocolApplicability(),
    port_shape_matched: bool | None = None,
) -> SampleEvidence:
    """Record the independent comparison and submit an applicable observed sample.

    The checker supplies its actual observed fields and comparison result. Sampling
    derives the bin selector from captured pins and keeps a failing comparison visible.
    A submitted sample is only a hit when the Toffee report counts a matching bin.
    """
    checkpoint = snapshot.checkpoint_id
    group_name = _checkpoint_group(snapshot.scenario_id, checkpoint)
    if comparison_performed != (comparison_passed is not None):
        raise ValueError("comparison_performed and comparison_passed disagree")

    # Recheck here even if the caller bypassed the agent. Never submit a
    # derived cross before validating its references against the actual window.
    require_protocol_evidence(
        applicability, snapshot.stimulus_id, snapshot.scenario_id, checkpoint,
        snapshot.stimulus_fields, snapshot.input_fields,
    )
    samples = _derived_cross_values(snapshot, applicability)
    sample = _checkpoint_sample(snapshot, applicability, port_shape_matched)
    sampled_point = None
    submitted_value = None
    if sample is not None:
        sampled_point, submitted_value = sample
        primary = group_name.partition(" / ")[0]
        samples.setdefault(primary, {})[sampled_point] = submitted_value
        if checkpoint == "CP-DATID-DIAG" and snapshot.refill.fields["beatMask"] == 0:
            # A compared write-only 01/11 window also exercises the local zero mask.
            # Parent acceptance and write effects remain outside this observation.
            samples.setdefault("G-REFILL", {})["CP-REFILL"] = 0

    metadata = {
        "stimulus_id": snapshot.stimulus_id,
        "scenario_id": snapshot.scenario_id,
        "checkpoint_id": checkpoint,
        "comparison_performed": comparison_performed,
        "comparison_passed": comparison_passed,
    }
    if applicability.endpoint_history is not None:
        metadata.update({key: value for key, value in vars(applicability).items() if value is not None})
    for name, values in samples.items():
        enabled = {point: point in values for point in _POINT_NAMES[name]}
        groups[name].sample({"enabled": enabled, **values}, metadata=metadata)

    return SampleEvidence(
        stimulus_id=snapshot.stimulus_id,
        scenario_id=snapshot.scenario_id,
        checkpoint_id=checkpoint,
        observed_value=observed_value,
        comparison_performed=comparison_performed,
        comparison_passed=comparison_passed,
        sampled_point=sampled_point,
        submitted_value=submitted_value,
        applicability=applicability,
    )


@dataclass(frozen=True)
class CoverageSelection:
    scenario_id: str
    checkpoint_id: str
    applicability: ProtocolApplicability = ProtocolApplicability()

    def __post_init__(self):
        _checkpoint_group(self.scenario_id, self.checkpoint_id)
        if not isinstance(self.applicability, ProtocolApplicability):
            raise TypeError("applicability must be a ProtocolApplicability")


class RxdatCoverage:
    """Observe the same checked transaction snapshot used by the agent."""

    def __init__(self, *, capture: bool = True):
        self.groups = instantiate_formal_groups(capture=capture)
        self._gap10_low = None

    def prepare(self, beat: DatBeat, stimulus_id: str, selection: CoverageSelection) -> None:
        """Validate any protocol claim before the transaction is offered."""
        self._require_gap10_prefix(beat, selection)
        require_protocol_evidence(
            selection.applicability, stimulus_id, selection.scenario_id,
            selection.checkpoint_id, self.input_fields(beat),
        )

    def _require_gap10_prefix(self, offered: DatBeat, selection: CoverageSelection) -> None:
        if (selection.applicability.endpoint_history == GAP10_HISTORY
                and offered.data_id == 2 and self._gap10_low != selection):
            raise ValueError("gap-10 high half requires the preceding compared low window")

    def observe(
        self,
        offered: DatBeat,
        observation: WindowObservation,
        selection: CoverageSelection,
        *,
        matched: bool,
    ) -> SampleEvidence:
        snapshot = RxdatSnapshot(
            stimulus_id=f"{observation.key.source_id}:{observation.key.ordinal}",
            scenario_id=selection.scenario_id,
            checkpoint_id=selection.checkpoint_id,
            stimulus_fields=self.input_fields(offered),
            input_fields=self.input_fields(observation.input),
            response=self._response(observation),
            refill=self._refill(observation),
        )
        self._require_gap10_prefix(offered, selection)
        evidence = sample_compared_checkpoint(
            self.groups,
            snapshot,
            observed_value=(snapshot.response, snapshot.refill),
            comparison_performed=True,
            comparison_passed=matched,
            applicability=selection.applicability,
            port_shape_matched=True,  # The environment only yields after native Bundle validation.
        )
        if (snapshot.stimulus_id == f"{GAP10_SOURCE}:1"
                and selection.applicability.endpoint_history == GAP10_HISTORY
                and matched and evidence.sampled_point == selection.checkpoint_id):
            self._gap10_low = selection
        return evidence

    @staticmethod
    def input_fields(beat: DatBeat) -> Mapping[str, int]:
        return MappingProxyType({
            "valid": beat.valid, "txnID": beat.txn_id, "homeNID": beat.home_nid,
            "opcode": beat.opcode, "respErr": beat.resp_err, "resp": beat.resp,
            "dbID": beat.db_id, "dataID": beat.data_id, "traceTag": beat.trace_tag,
            "data": beat.data, "dataCheck": beat.data_check, "poison": beat.poison,
        })

    @staticmethod
    def _response(observation: WindowObservation) -> RxdatLaneSnapshot:
        lane = observation.response
        return RxdatLaneSnapshot(lane.valid, MappingProxyType({
            "mshrId": lane.mshr_id, "last": lane.last, "corrupt": lane.corrupt,
            "chiOpcode": lane.opcode, "homeNID": lane.home_nid, "dbID": lane.db_id,
            "resp": lane.resp, "respErr": lane.resp_err, "traceTag": lane.trace_tag,
        }))

    @staticmethod
    def _refill(observation: WindowObservation) -> RxdatLaneSnapshot:
        lane = observation.refill
        return RxdatLaneSnapshot(lane.valid, MappingProxyType({
            "id": lane.mshr_id, "data_data": (lane.high_data << 256) | lane.low_data,
            "beatMask": lane.beat_mask,
        }))


# Only consume reviewed, digest-pinned artifacts. A caller cannot register a
# path, supply an authorization bit, or convert a replay into an emission.
GAP10_HISTORY = "operator_inputs/rxdat-wb-overlap-20261218/llc-overlap/gap-10.log"
GAP10_SOURCE = "wb-overlap-read"
GAP10_DATACHECK = "operator_inputs/rxdat-witness-20261218/rtl/LCredit2Decoupled_2.sv"
GAP10_POISON_CLEAR = "operator_inputs/gap10-link-20261218/rtl/MMIODiverger.sv"
_GAP10_CHECKPOINTS = {
    ("S-LINE-POS", "CP-CHI-LINE"): {(None, None)},
    ("S-RESPERR-OK", "CP-CHI-RESPERR"): {(None, None)},
    ("S-CHI-DATACHECK", "CP-CHI-DATACHECK"): {
        (GAP10_DATACHECK, None),
        (GAP10_DATACHECK, GAP10_POISON_CLEAR),
    },
    ("S-CHI-POISON", "CP-CHI-POISON"): {(GAP10_DATACHECK, GAP10_POISON_CLEAR)},
}

_REPLAY = "operator_inputs/llc-ordinary-dat-20261211/"
_CAPTURE_DIGESTS = MappingProxyType({
    _REPLAY + "observed-target.json": "15f5bf6f439e8a539da3dbc41bf75e45149339ba0245fcd4ba2a24e5967d3bc8",
    _REPLAY + "target-id-control.json": "95908fab65b5d4564aa08d2a63960c5b34f40bafa22f3955eaf571475c7b869e",
})


def _pinned_bytes(reference: str, digest: str) -> bytes:
    path = historical_path("l2", "rxdat") / reference
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"changed protocol evidence: {reference}")
    return raw


def _require_gap10_window(claim, stimulus_id, scenario, checkpoint, offered):
    from suites.cache.l2.testbenches.rxdat.checker import check_compdata_identity
    from suites.cache.l2.testbenches.rxdat.env.replay import gap10_emission

    selector = (scenario, checkpoint)
    if selector not in _GAP10_CHECKPOINTS:
        raise ValueError(f"gap-10 history does not qualify {scenario}/{checkpoint}")
    if (claim.data_check_binding, claim.poison_binding) not in _GAP10_CHECKPOINTS[selector]:
        raise ValueError(f"gap-10 has no such feature binding for {checkpoint}")
    fault_bit = claim.data_check_fault_bit
    if fault_bit is not None and (checkpoint != "CP-CHI-DATACHECK" or fault_bit != 31):
        raise ValueError("gap-10 qualifies only the declared high-half DataCheck bit 31 fault")
    if claim.data_check_binding is not None:
        _pinned_bytes(
            GAP10_DATACHECK, "8895d384eaab15be289a1aa598804c134d113b97e4ce2d8863a321f42c077385",
        )
    if claim.poison_binding is not None:
        # The reviewed ordinary cache path only qualifies all-clear Poison.
        # The high-half parity control is registered under CP-CHI-DATACHECK.
        _pinned_bytes(
            GAP10_POISON_CLEAR, "a06b6a6cfc857cc247da09c97fb2372c3fffc0cea79b3008c8dd22fdf98e33aa",
        )
    windows = (f"{GAP10_SOURCE}:1", f"{GAP10_SOURCE}:2")
    if stimulus_id not in windows:
        raise ValueError(f"gap-10 has no reviewed window {stimulus_id!r}")

    emission = gap10_emission()
    original, _ = emission.original
    routed, _ = emission.routed
    completer = (routed >> 4) & 0x7FF
    # E.b pp. 2-99–100, 4-197, 4-211, 9-335–338, 13-432. This is the
    # aligned, normal, non-DMT ReadNotSharedDirty with ExpCompAck.
    if (original ^ routed != 0x20
            or ((routed >> 62) & 0x3FF, (routed >> 72) & ((1 << 48) - 1), (routed >> 142) & 3)
            != (0x26 | (6 << 7), 0x80000000, 0b10)):
        raise ValueError("gap-10 request does not match the reviewed ordinary read")
    check_compdata_identity(original, emission.words)
    for index, (word, beat) in enumerate(zip(emission.words, emission.beats, strict=True)):
        if (((word >> 15) & 0x7FF, (word >> 77) & 3, beat.data_id, beat.home_nid,
             beat.opcode, beat.resp, beat.resp_err, beat.db_id)
                != (completer, 0, index * 2, completer, 4, 2, 0, 0)):
            raise ValueError(f"gap-10 response differs from the reviewed CompData at beat {index}")
    index = windows.index(stimulus_id)
    expected = dict(RxdatCoverage.input_fields(emission.beats[index]))
    if claim.data_check_binding is not None and (expected["poison"] or _mismatched_check_bytes(expected)):
        raise ValueError("gap-10 DataCheck requires a clean original producer codeword")
    if fault_bit is not None and index == 1:
        # Model a single in-transit check-bit error after the reviewed launch.
        expected["dataCheck"] ^= 1 << fault_bit
    if offered != expected:
        raise ValueError("gap-10 offered DAT differs from the reviewed position or fields")


def require_protocol_evidence(
    claim: ProtocolApplicability,
    stimulus_id: str,
    scenario: str,
    checkpoint: str,
    offered: Mapping[str, int],
    actual: Mapping[str, int] | None = None,
) -> None:
    """Resolve the one qualified ordinary read and reject diagnostic captures."""
    if type(claim) is not ProtocolApplicability:
        raise TypeError("expected ProtocolApplicability")
    history = claim.endpoint_history
    if claim.data_check_fault_bit is not None and history != GAP10_HISTORY:
        raise ValueError("DataCheck fault requires the reviewed gap-10 history")
    if history is None:
        if claim.data_check_binding is not None or claim.poison_binding is not None:
            raise ValueError("feature binding requires endpoint history")
        return
    if actual is not None and actual != offered:
        raise ValueError("protocol evidence cannot cover a changed input window")
    if history == GAP10_HISTORY:
        _require_gap10_window(claim, stimulus_id, scenario, checkpoint, offered)
        return
    if history not in _CAPTURE_DIGESTS:
        raise ValueError(f"unreviewed endpoint history: {history!r}")
    capture = json.loads(_pinned_bytes(history, _CAPTURE_DIGESTS[history]))
    control = history == _REPLAY + "target-id-control.json"
    if capture.get("target_id_control", False) is not control:
        raise ValueError("replay control marker disagrees with witness")

    # Bind the pinned review to its baseline and raw RN launch log. Verify
    # actual emission independently of the decoded fields in the replay.
    _pinned_bytes(_REPLAY + "review.md", "b454bfcd826eeb66b3fa375fd501e1907690cacfefc10185945eae4b272cf8a7")
    _pinned_bytes("inputs/context/baseline.json", "1102fc506aba60c5ad65471e5ff0218ebff2852f5eddda58f36c8339449131f8")
    log = _pinned_bytes(_REPLAY + "run.log", capture["opened_llc_log_sha256"])
    emitted = [int(row.split()[-1], 16) for row in log.splitlines() if row.startswith(b"RN DAT ")]
    replayed = [int(row["flit"], 16) for row in capture["rx_dat"]]
    request, = capture["tx_req"]
    req = int(request["flit"], 16)
    fields = capture["decoded_dat"]
    if len(emitted) != 2 or len(fields) != 2 or len(replayed) != 2:
        raise ValueError("incomplete ordinary read history")
    requester = (req >> 15) & 0x7FF
    txn_id = (req >> 26) & 0xFFF
    for index, (raw, replay, beat) in enumerate(zip(emitted, replayed, fields, strict=True)):
        # The reviewed diagnostic replaces exactly TgtID with ReadReq.SrcID.
        expected = (raw & ~(0x7FF << 4)) | (requester << 4) if control else raw
        if replay != expected or beat["dataID"] != 2 * index:
            raise ValueError("replay differs from reviewed producer DAT order or edit")
        if (beat["tgtID"], beat["txnID"]) != ((replay >> 4) & 0x7FF, (replay >> 26) & 0xFFF):
            raise ValueError("decoded DAT identity differs from replay")

    # Match exactly one position, including full TxnID, payload and check bits.
    position = offered["dataID"]
    if not offered["valid"] or position not in (0, 2) or any(
        fields[position // 2][key] != value for key, value in offered.items() if key != "valid"
    ):
        raise ValueError("offered DAT does not match the recorded transaction")
    if control:
        raise ValueError(f"diagnostic target control at DataID {position} is not a producer emission")
    # IHI 0050E.b §2.6.1, Fig 2-26, step 3, for this non-DMT read.
    mismatches = [beat["dataID"] for beat in fields
                  if beat["txnID"] != txn_id or beat["tgtID"] != requester]
    if mismatches:
        raise ValueError(f"CompData TxnID or TgtID differs from ReadReq identity at DataIDs {mismatches}")

    # Neither reviewed artifact authorizes a protocol window or a feature
    # mapping. Do not infer one from matching payload or enabled features.
    raise ValueError(f"no approved window or feature binding for {stimulus_id} {scenario}/{checkpoint}")
