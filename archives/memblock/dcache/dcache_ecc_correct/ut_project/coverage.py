"""Functional coverage model for the DCacheEccCorrect RTL unit test.

The model is intentionally traceable to the design/verification contracts:

- Group `tag_correct` covers G-TAG-CORRECT (REQ-TAG-ENABLE, REQ-TAG-HOLD,
  REQ-RESET) and checkpoints C-TAG-ENABLE, C-TAG-HOLD, C-RESET.  It observes
  the registered tag path: io_tagEnable, reset, clock, io_tag_0..3,
  io_tagErrorMask_0..3 and the corrected outputs io_correctedTag_0..3.
- Group `data_correct` covers G-DATA-CORRECT (REQ-DATA-XOR,
  REQ-BANK-INDEPENDENT) and checkpoints C-DATA-XOR, C-BANK-INDEPENDENT.  It
  observes the combinational data path: io_data_0..31,
  io_dataErrorMask_0..31 and io_correctedData_0..31, together with the
  single-variable controls reset, io_tagEnable, clock level and tag inputs.
- Group `mask_boundary` covers G-MASK-BOUNDARY (REQ-MASK-APPLY,
  REQ-LEGAL-DOMAIN) and checkpoints C-MASK-APPLY, C-LEGAL-DOMAIN.  It records
  zero/single-bit masks as production-reachable candidates and multi-bit masks
  separately as port-stress experiments.  S-LEGAL-DOMAIN remains deferred and
  S-UPSTREAM-FLAGS is out of domain for this DUT; neither is represented as a
  passable functional bin.

Sampling is performed by the monitor/checker path after a real observation is
compared against the independent model: the environment passes the observed
snapshot fields into `DCacheEccCorrectCoverage.sample_tag_way`,
`sample_data_bank` and `sample_mask`.  No group is fed by DUT-internal state.
Auxiliary self-check instances use `capture=False` so they never enter the
formal functional coverage report.
"""

from __future__ import annotations

from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

TAG_WAYS = 4
TAG_BITS = 36
DATA_BANKS = 32
DATA_BITS = 16


def classify_mask(mask_value: int, width: int) -> tuple[str, int]:
    """Classify a mask value and return (class_name, single_bit_index).

    The index is -1 when the mask is not a single-bit mask.  This helper only
    describes the observed input pattern; it never computes a DUT expected
    result.
    """

    mask = int(mask_value) & ((1 << width) - 1)
    if mask == 0:
        return "zero", -1
    if mask & (mask - 1) == 0:
        return "single_bit", mask.bit_length() - 1
    return "multi_bit", -1


def classify_pattern(value: int, width: int) -> str:
    """Classify an observed data/tag bit pattern into boundary classes."""

    full = (1 << width) - 1
    val = int(value) & full
    if val == 0:
        return "zero"
    if val == full:
        return "all_ones"
    if val & (val - 1) == 0:
        return "single_bit"
    alternating = sum(1 << bit for bit in range(0, width, 2))
    if val == alternating or val == (full ^ alternating):
        return "alternating"
    return "other"


def classify_tag_event(
    *,
    reset: int,
    tag_enable: int,
    captured_valid: bool,
    prev_enable: int,
    reset_prev: int,
) -> str:
    """Classify the tag-path edge event from observed pins and history.

    The history flags are maintained by the monitor from observed inputs; the
    classification never reads DUT internal registers.
    """

    rst = int(bool(reset))
    en = int(bool(tag_enable))
    if rst:
        return "reset_assert_enable1" if en else "reset_assert_enable0"
    if int(bool(reset_prev)) and not en:
        return "reset_release_idle"
    if en:
        if captured_valid and not int(bool(prev_enable)):
            return "reenable"
        return "enable_capture"
    if captured_valid:
        return "hold_cycle"
    return "idle"


def classify_data_control(*, reset: int, tag_enable: int) -> str:
    """Classify the observed data-path control context."""

    rst = int(bool(reset))
    en = int(bool(tag_enable))
    if rst:
        return "reset_enable1" if en else "reset_enable0"
    return "run_enable1" if en else "run_enable0"


def _bit_bins(width: int) -> dict[str, Any]:
    bins: dict[str, Any] = {"none": Bin.values(-1)}
    for bit in range(width):
        bins[f"bit_{bit}"] = Bin.values(bit)
    return bins


def _index_bins(prefix: str, count: int) -> dict[str, Any]:
    bins: dict[str, Any] = {"none": Bin.values(-1)}
    for idx in range(count):
        bins[f"{prefix}_{idx}"] = Bin.values(idx)
    return bins


TAG_CORRECT = CoverGroupDef(
    "tag_correct",
    (
        CoverPointDef(
            "tag_event",
            {
                "idle": Bin.values("idle"),
                "enable_capture": Bin.values("enable_capture"),
                "hold_cycle": Bin.values("hold_cycle"),
                "reenable": Bin.values("reenable"),
                "reset_assert_enable0": Bin.values("reset_assert_enable0"),
                "reset_assert_enable1": Bin.values("reset_assert_enable1"),
                "reset_release_idle": Bin.values("reset_release_idle"),
            },
            description=(
                "C-TAG-ENABLE/C-TAG-HOLD/C-RESET; S-TAG-ENABLE-BASIC/"
                "S-TAG-ENABLE-BOUNDARY/S-TAG-HOLD/S-TAG-HOLD-REENABLE/"
                "S-RESET-TAG; observe io_tagEnable/reset at rising clock edge "
                "with monitor history and io_correctedTag_0..3"
            ),
        ),
        CoverPointDef(
            "tag_way",
            {f"way_{way}": Bin.values(way) for way in range(TAG_WAYS)},
            description=(
                "REQ-TAG-ENABLE/REQ-BANK-INDEPENDENT; C-TAG-ENABLE/"
                "C-BANK-INDEPENDENT; S-TAG-ENABLE-BASIC/S-INTERLEAVE-WAY-BANK; "
                "observe io_correctedTag_i per way"
            ),
        ),
        CoverPointDef(
            "tag_mask_class",
            {
                "zero": Bin.values("zero"),
                "single_bit": Bin.values("single_bit"),
                "multi_bit": Bin.values("multi_bit"),
            },
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-TAG; observe "
                "io_tagErrorMask_i classification (multi_bit is port stress)"
            ),
        ),
        CoverPointDef(
            "tag_value_class",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "single_bit": Bin.values("single_bit"),
                "alternating": Bin.values("alternating"),
                "other": Bin.values("other"),
            },
            description=(
                "REQ-TAG-ENABLE; C-TAG-ENABLE; S-TAG-ENABLE-BOUNDARY; observe "
                "io_tag_i captured value pattern across 36 bits"
            ),
        ),
        CoverPointDef(
            "tag_bit_index",
            _bit_bins(TAG_BITS),
            description=(
                "REQ-TAG-ENABLE; C-TAG-ENABLE; S-TAG-ENABLE-BOUNDARY; single-bit "
                "mask position over all 36 tag bits per way (none for non-single)"
            ),
        ),
        CoverPointDef(
            "tag_changed_way",
            _index_bins("way", TAG_WAYS),
            description=(
                "REQ-BANK-INDEPENDENT; C-BANK-INDEPENDENT; "
                "S-INTERLEAVE-WAY-BANK; observe which single way changed while "
                "the other three ways stayed stable (none when not isolated)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "tag_way_x_bit",
            ("tag_way", "tag_bit_index"),
            description=(
                "REQ-TAG-ENABLE; S-TAG-ENABLE-BOUNDARY; 4 ways x 36 single-bit "
                "positions plus the non-single bin per way"
            ),
        ),
        CrossDef(
            "tag_way_x_mask_class",
            ("tag_way", "tag_mask_class"),
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-TAG; each tag way "
                "observed with zero, single-bit and multi-bit masks"
            ),
        ),
    ),
    description=(
        "G-TAG-CORRECT: REQ-TAG-ENABLE, REQ-TAG-HOLD, REQ-RESET; checkpoints "
        "C-TAG-ENABLE, C-TAG-HOLD, C-RESET; scenarios S-TAG-ENABLE-BASIC, "
        "S-TAG-ENABLE-BOUNDARY, S-TAG-HOLD, S-TAG-HOLD-REENABLE, S-RESET-TAG; "
        "observation: clock, reset, io_tagEnable, io_tag_0..3, "
        "io_tagErrorMask_0..3, io_correctedTag_0..3 (all 4x36 bits)."
    ),
)


DATA_CORRECT = CoverGroupDef(
    "data_correct",
    (
        CoverPointDef(
            "data_bank",
            {f"bank_{bank}": Bin.values(bank) for bank in range(DATA_BANKS)},
            description=(
                "REQ-DATA-XOR/REQ-BANK-INDEPENDENT; C-DATA-XOR/"
                "C-BANK-INDEPENDENT; S-DATA-XOR-BASIC/S-INTERLEAVE-WAY-BANK; "
                "observe io_correctedData_i per bank"
            ),
        ),
        CoverPointDef(
            "data_mask_class",
            {
                "zero": Bin.values("zero"),
                "single_bit": Bin.values("single_bit"),
                "multi_bit": Bin.values("multi_bit"),
            },
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-DATA; observe "
                "io_dataErrorMask_i classification (multi_bit is port stress)"
            ),
        ),
        CoverPointDef(
            "data_value_class",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "single_bit": Bin.values("single_bit"),
                "alternating": Bin.values("alternating"),
                "other": Bin.values("other"),
            },
            description=(
                "REQ-DATA-XOR; C-DATA-XOR; S-DATA-XOR-BASIC; observe io_data_i "
                "pattern across 16 bits per bank"
            ),
        ),
        CoverPointDef(
            "data_bit_index",
            _bit_bins(DATA_BITS),
            description=(
                "REQ-DATA-XOR; C-DATA-XOR; S-DATA-XOR-BASIC; single-bit mask "
                "position over all 16 data bits per bank (none for non-single)"
            ),
        ),
        CoverPointDef(
            "data_control",
            {
                "run_enable0": Bin.values("run_enable0"),
                "run_enable1": Bin.values("run_enable1"),
                "reset_enable0": Bin.values("reset_enable0"),
                "reset_enable1": Bin.values("reset_enable1"),
            },
            description=(
                "REQ-DATA-XOR/REQ-RESET; C-DATA-XOR/C-RESET; "
                "S-DATA-XOR-INDEPENDENT/S-RESET-DATA-PATH; observe reset and "
                "io_tagEnable combinations while data is stable"
            ),
        ),
        CoverPointDef(
            "data_clock_level",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description=(
                "REQ-DATA-XOR; C-DATA-XOR; S-DATA-XOR-INDEPENDENT; observe "
                "clock level during a combinational data observation"
            ),
        ),
        CoverPointDef(
            "data_tag_input_changed",
            {"stable": Bin.values(0), "changed": Bin.values(1)},
            description=(
                "REQ-DATA-XOR; C-DATA-XOR; S-DATA-XOR-INDEPENDENT; observe "
                "whether tag inputs changed while data inputs were fixed"
            ),
        ),
        CoverPointDef(
            "data_changed_bank",
            _index_bins("bank", DATA_BANKS),
            description=(
                "REQ-BANK-INDEPENDENT; C-BANK-INDEPENDENT; "
                "S-INTERLEAVE-WAY-BANK; observe which single bank changed while "
                "the other 31 banks stayed stable (none when not isolated)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "data_bank_x_bit",
            ("data_bank", "data_bit_index"),
            description=(
                "REQ-DATA-XOR; S-DATA-XOR-BASIC; 32 banks x 16 single-bit "
                "positions plus the non-single bin per bank"
            ),
        ),
        CrossDef(
            "data_bank_x_mask_class",
            ("data_bank", "data_mask_class"),
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-DATA; each data bank "
                "observed with zero, single-bit and multi-bit masks"
            ),
        ),
    ),
    description=(
        "G-DATA-CORRECT: REQ-DATA-XOR, REQ-BANK-INDEPENDENT; checkpoints "
        "C-DATA-XOR, C-BANK-INDEPENDENT; scenarios S-DATA-XOR-BASIC, "
        "S-DATA-XOR-INDEPENDENT, S-INTERLEAVE-WAY-BANK, S-RESET-DATA-PATH; "
        "observation: io_data_0..31, io_dataErrorMask_0..31, "
        "io_correctedData_0..31 (all 32x16 bits), reset, io_tagEnable, clock, "
        "io_tag_0..3."
    ),
)


MASK_BOUNDARY = CoverGroupDef(
    "mask_boundary",
    (
        CoverPointDef(
            "mask_path",
            {"tag": Bin.values("tag"), "data": Bin.values("data")},
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-TAG/"
                "S-MASK-APPLY-DATA; distinguish io_tagErrorMask_0..3 and "
                "io_dataErrorMask_0..31 observations"
            ),
        ),
        CoverPointDef(
            "mask_class",
            {
                "zero": Bin.values("zero"),
                "single_bit": Bin.values("single_bit"),
                "multi_bit": Bin.values("multi_bit"),
            },
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-TAG/"
                "S-MASK-APPLY-DATA; mask popcount class for both paths"
            ),
        ),
        CoverPointDef(
            "mask_domain",
            {
                "production_candidate_zero": Bin.values(
                    "production_candidate_zero"
                ),
                "production_candidate_single_bit": Bin.values(
                    "production_candidate_single_bit"
                ),
                "port_stress_multi_bit": Bin.values("port_stress_multi_bit"),
            },
            description=(
                "REQ-MASK-APPLY/REQ-LEGAL-DOMAIN; C-MASK-APPLY/C-LEGAL-DOMAIN; "
                "S-LEGAL-DOMAIN is deferred/open and S-UPSTREAM-FLAGS is "
                "out-of-domain; zero/single-bit are production-reachable "
                "candidates while multi-bit is recorded only as port stress"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "mask_path_x_class",
            ("mask_path", "mask_class"),
            description=(
                "REQ-MASK-APPLY; C-MASK-APPLY; S-MASK-APPLY-TAG/"
                "S-MASK-APPLY-DATA; tag and data paths each observed with zero, "
                "single-bit and multi-bit masks"
            ),
        ),
    ),
    description=(
        "G-MASK-BOUNDARY: REQ-MASK-APPLY, REQ-LEGAL-DOMAIN; checkpoints "
        "C-MASK-APPLY, C-LEGAL-DOMAIN; scenarios S-MASK-APPLY-TAG, "
        "S-MASK-APPLY-DATA, S-LEGAL-DOMAIN (deferred/open), S-UPSTREAM-FLAGS "
        "(out-of-domain); observation: io_tagErrorMask_0..3, "
        "io_dataErrorMask_0..31, io_correctedTag_0..3, io_correctedData_0..31."
    ),
)


COVERAGE_GROUPS = (TAG_CORRECT, DATA_CORRECT, MASK_BOUNDARY)

# Exact contract IDs kept as standalone string constants so the coverage model
# can be audited mechanically against the design/verification specifications.
REQUIREMENT_IDS = (
    "REQ-TAG-ENABLE",
    "REQ-TAG-HOLD",
    "REQ-RESET",
    "REQ-DATA-XOR",
    "REQ-BANK-INDEPENDENT",
    "REQ-MASK-APPLY",
    "REQ-LEGAL-DOMAIN",
)

CHECKPOINT_IDS = (
    "C-TAG-ENABLE",
    "C-TAG-HOLD",
    "C-RESET",
    "C-DATA-XOR",
    "C-BANK-INDEPENDENT",
    "C-MASK-APPLY",
    "C-LEGAL-DOMAIN",
)

SCENARIO_IDS = (
    "S-TAG-ENABLE-BASIC",
    "S-TAG-ENABLE-BOUNDARY",
    "S-TAG-HOLD",
    "S-TAG-HOLD-REENABLE",
    "S-RESET-TAG",
    "S-RESET-DATA-PATH",
    "S-DATA-XOR-BASIC",
    "S-DATA-XOR-INDEPENDENT",
    "S-INTERLEAVE-WAY-BANK",
    "S-MASK-APPLY-TAG",
    "S-MASK-APPLY-DATA",
    "S-LEGAL-DOMAIN",
    "S-UPSTREAM-FLAGS",
)


class DCacheEccCorrectCoverage:
    """Manual-sampling coverage facade used by the monitor/checker path.

    The environment creates one instance per test case with the default
    `capture=True` for the formal groups.  Auxiliary model self-checks create
    an instance with `capture=False` and inspect `report()` locally.
    """

    def __init__(self, *, prefix: str = "dcache_ecc", capture: bool = True) -> None:
        self.capture = bool(capture)
        self.tag_correct = TAG_CORRECT.instantiate(
            f"{prefix}.tag_correct", capture=self.capture
        )
        self.data_correct = DATA_CORRECT.instantiate(
            f"{prefix}.data_correct", capture=self.capture
        )
        self.mask_boundary = MASK_BOUNDARY.instantiate(
            f"{prefix}.mask_boundary", capture=self.capture
        )

    def groups(self) -> tuple[Any, ...]:
        return (self.tag_correct, self.data_correct, self.mask_boundary)

    def sample_mask(self, *, path: str, mask_value: int, width: int) -> Any:
        mask_class, _ = classify_mask(mask_value, width)
        domain = {
            "zero": "production_candidate_zero",
            "single_bit": "production_candidate_single_bit",
            "multi_bit": "port_stress_multi_bit",
        }[mask_class]
        return self.mask_boundary.sample(
            {
                "mask_path": path,
                "mask_class": mask_class,
                "mask_domain": domain,
            }
        )

    def sample_tag_way(
        self,
        *,
        way: int,
        reset: int,
        tag_enable: int,
        captured_valid: bool,
        prev_enable: int,
        reset_prev: int,
        tag_value: int,
        mask_value: int,
        changed_way: int = -1,
    ) -> Any:
        mask_class, bit_index = classify_mask(mask_value, TAG_BITS)
        event = classify_tag_event(
            reset=reset,
            tag_enable=tag_enable,
            captured_valid=captured_valid,
            prev_enable=prev_enable,
            reset_prev=reset_prev,
        )
        result = self.tag_correct.sample(
            {
                "tag_event": event,
                "tag_way": int(way),
                "tag_mask_class": mask_class,
                "tag_value_class": classify_pattern(tag_value, TAG_BITS),
                "tag_bit_index": bit_index,
                "tag_changed_way": int(changed_way),
            }
        )
        self.sample_mask(path="tag", mask_value=mask_value, width=TAG_BITS)
        return result

    def sample_data_bank(
        self,
        *,
        bank: int,
        reset: int,
        tag_enable: int,
        clock_level: int,
        tag_input_changed: int,
        data_value: int,
        mask_value: int,
        changed_bank: int = -1,
    ) -> Any:
        mask_class, bit_index = classify_mask(mask_value, DATA_BITS)
        result = self.data_correct.sample(
            {
                "data_bank": int(bank),
                "data_mask_class": mask_class,
                "data_value_class": classify_pattern(data_value, DATA_BITS),
                "data_bit_index": bit_index,
                "data_control": classify_data_control(
                    reset=reset, tag_enable=tag_enable
                ),
                "data_clock_level": int(bool(clock_level)),
                "data_tag_input_changed": int(bool(tag_input_changed)),
                "data_changed_bank": int(changed_bank),
            }
        )
        self.sample_mask(path="data", mask_value=mask_value, width=DATA_BITS)
        return result


def selftest_coverage_model() -> dict[str, Any]:
    """Exercise every bin of the model with synthetic snapshots.

    This is an auxiliary model consistency check only: it uses `capture=False`
    and never claims that the DUT was driven or compared.
    """

    cov = DCacheEccCorrectCoverage(prefix="selftest", capture=False)

    patterns = ("zero", "all_ones", "single_bit", "alternating", "other")
    tag_pattern_values = {
        "zero": 0,
        "all_ones": (1 << TAG_BITS) - 1,
        "single_bit": 1 << 5,
        "alternating": sum(1 << b for b in range(0, TAG_BITS, 2)),
        "other": 0b11 << 10,
    }
    data_pattern_values = {
        "zero": 0,
        "all_ones": (1 << DATA_BITS) - 1,
        "single_bit": 1 << 3,
        "alternating": sum(1 << b for b in range(0, DATA_BITS, 2)),
        "other": 0b11 << 4,
    }

    # Tag: all ways x bits, mask classes, patterns, events and isolated changes.
    for way in range(TAG_WAYS):
        for bit in range(TAG_BITS):
            cov.sample_tag_way(
                way=way,
                reset=0,
                tag_enable=1,
                captured_valid=True,
                prev_enable=1,
                reset_prev=0,
                tag_value=tag_pattern_values["single_bit"],
                mask_value=1 << bit,
                changed_way=way,
            )
        for mask_class, mask_value in (
            ("zero", 0),
            ("multi_bit", (1 << 2) | (1 << 7)),
        ):
            for pattern in patterns:
                cov.sample_tag_way(
                    way=way,
                    reset=0,
                    tag_enable=1,
                    captured_valid=True,
                    prev_enable=1,
                    reset_prev=0,
                    tag_value=tag_pattern_values[pattern],
                    mask_value=mask_value,
                    changed_way=-1,
                )
        cov.sample_tag_way(
            way=way,
            reset=0,
            tag_enable=1,
            captured_valid=True,
            prev_enable=1,
            reset_prev=0,
            tag_value=tag_pattern_values["other"],
            mask_value=(1 << 3) | (1 << 9),
            changed_way=-1,
        )

    # Every tag event classification, including reset and re-enable phases.
    for way in range(TAG_WAYS):
        cov.sample_tag_way(
            way=way,
            reset=0,
            tag_enable=0,
            captured_valid=False,
            prev_enable=0,
            reset_prev=0,
            tag_value=0,
            mask_value=0,
        )
        cov.sample_tag_way(
            way=way,
            reset=0,
            tag_enable=1,
            captured_valid=True,
            prev_enable=0,
            reset_prev=0,
            tag_value=1,
            mask_value=1,
        )
        cov.sample_tag_way(
            way=way,
            reset=0,
            tag_enable=0,
            captured_valid=True,
            prev_enable=1,
            reset_prev=0,
            tag_value=1,
            mask_value=1,
        )
        cov.sample_tag_way(
            way=way,
            reset=1,
            tag_enable=0,
            captured_valid=False,
            prev_enable=1,
            reset_prev=0,
            tag_value=1,
            mask_value=1,
        )
        cov.sample_tag_way(
            way=way,
            reset=1,
            tag_enable=1,
            captured_valid=False,
            prev_enable=1,
            reset_prev=0,
            tag_value=1,
            mask_value=1,
        )
        cov.sample_tag_way(
            way=way,
            reset=0,
            tag_enable=0,
            captured_valid=False,
            prev_enable=0,
            reset_prev=1,
            tag_value=1,
            mask_value=1,
        )

    # Data: all banks x bits, mask classes, patterns, controls and isolation.
    for bank in range(DATA_BANKS):
        for bit in range(DATA_BITS):
            cov.sample_data_bank(
                bank=bank,
                reset=0,
                tag_enable=0,
                clock_level=0,
                tag_input_changed=0,
                data_value=data_pattern_values["single_bit"],
                mask_value=1 << bit,
                changed_bank=bank,
            )
        for mask_class, mask_value in (
            ("zero", 0),
            ("multi_bit", (1 << 1) | (1 << 6)),
        ):
            for pattern in patterns:
                cov.sample_data_bank(
                    bank=bank,
                    reset=0,
                    tag_enable=0,
                    clock_level=0,
                    tag_input_changed=0,
                    data_value=data_pattern_values[pattern],
                    mask_value=mask_value,
                    changed_bank=-1,
                )
        for control in (
            ("run_enable0", 0, 0),
            ("run_enable1", 0, 1),
            ("reset_enable0", 1, 0),
            ("reset_enable1", 1, 1),
        ):
            name, reset_value, enable_value = control
            cov.sample_data_bank(
                bank=bank,
                reset=reset_value,
                tag_enable=enable_value,
                clock_level=bank & 1,
                tag_input_changed=bank & 1,
                data_value=data_pattern_values["other"],
                mask_value=(1 << 2) | (1 << 11),
                changed_bank=-1,
            )

    reports = {
        "tag_correct": cov.tag_correct.report(),
        "data_correct": cov.data_correct.report(),
        "mask_boundary": cov.mask_boundary.report(),
    }
    group_by_name = {
        "tag_correct": cov.tag_correct,
        "data_correct": cov.data_correct,
        "mask_boundary": cov.mask_boundary,
    }
    for name, report in reports.items():
        if not report["goal_met"] or report["coverage"] < 100.0:
            raise AssertionError(
                f"coverage model self-check incomplete for {name}: "
                f"coverage={report['coverage']} "
                f"uncovered={group_by_name[name].uncovered()}"
            )
    return reports


__all__ = [
    "TAG_CORRECT",
    "DATA_CORRECT",
    "MASK_BOUNDARY",
    "COVERAGE_GROUPS",
    "REQUIREMENT_IDS",
    "CHECKPOINT_IDS",
    "SCENARIO_IDS",
    "DCacheEccCorrectCoverage",
    "classify_mask",
    "classify_pattern",
    "classify_tag_event",
    "classify_data_control",
    "selftest_coverage_model",
]
