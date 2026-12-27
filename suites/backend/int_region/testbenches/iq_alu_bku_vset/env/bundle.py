"""Port bundles bound to the generated IssueQueueAluBkuVset native package."""

from __future__ import annotations

from toffee import Bundle


INPUT_PREFIXES = (
    "io_flush_",
    "io_enq_0_",
    "io_enq_1_",
    "io_og0Resp_",
    "io_og1Resp_",
    "io_wbBusyTableRead_",
    "io_busyTableF2I",
    "io_wakeupFromWB_",
    "io_wakeupFromIQ_",
    "io_wakeupFromF2I_",
    "io_wakeupFromWBDelayed_",
    "io_wakeupFromIQDelayed_",
    "io_og0Cancel_",
    "io_ldCancel_",
    "io_replaceRCIdx_",
)

OUTPUT_PREFIXES = (
    "io_enq_0_ready",
    "io_wbBusyTableWrite_",
    "io_wakeupToIQ_",
    "io_validCntDeqVec_",
    "io_deqDelay_",
    "io_deqOg1Payload_",
)

EXCLUDED_INPUTS = frozenset({"io_enq_0_ready"})


def _matching_ports(dut, prefixes: tuple[str, ...], excluded: frozenset[str] = frozenset()):
    names = []
    for name in dut.__dict__:
        if name in excluded:
            continue
        if any(name.startswith(prefix) for prefix in prefixes):
            value = getattr(dut, name)
            if all(callable(getattr(value, method, None)) for method in ("Set", "U", "W")):
                names.append(name)
    return {name: getattr(dut, name) for name in sorted(names)}


def build_bundles(dut):
    """Bind all issue-queue input and output families on the real DUT.

    ``clock`` is intentionally excluded: the Execution backend owns the clock
    pin, while every other input is driven through the input bundle.
    """

    input_schema = {"reset": dut.reset, **_matching_ports(dut, INPUT_PREFIXES, EXCLUDED_INPUTS)}
    output_schema = _matching_ports(dut, OUTPUT_PREFIXES)

    required_inputs = {
        "reset",
        "io_flush_valid",
        "io_enq_0_valid",
        "io_enq_1_valid",
        "io_wbBusyTableRead_0_intWbBusyTable",
    }
    required_outputs = {
        "io_enq_0_ready",
        "io_wbBusyTableWrite_0_intWbBusyTable",
        "io_wakeupToIQ_0_valid",
        "io_validCntDeqVec_0",
        "io_deqDelay_0_valid",
        "io_deqOg1Payload_0_fuOpType",
    }
    missing_inputs = sorted(required_inputs - input_schema.keys())
    missing_outputs = sorted(required_outputs - output_schema.keys())
    if missing_inputs or missing_outputs:
        raise RuntimeError(
            f"IssueQueueAluBkuVset port binding incomplete: "
            f"missing_inputs={missing_inputs}, missing_outputs={missing_outputs}"
        )

    inputs = Bundle.bind(dut, input_schema, path="inputs")
    outputs = Bundle.bind(dut, output_schema, path="outputs")
    return inputs, outputs


def input_names(inputs: Bundle) -> tuple[str, ...]:
    """Return the bound input leaf names for reset/driver diagnostics."""

    return tuple(sorted(name for name in inputs.__dict__ if not name.startswith("_")))


def input_paths(dut) -> tuple[str, ...]:
    """Return real DUT attribute names that belong to the input bundle."""

    return ("reset", *_matching_ports(dut, INPUT_PREFIXES, EXCLUDED_INPUTS).keys())


def output_paths(dut) -> tuple[str, ...]:
    """Return real DUT attribute names that belong to the output bundle."""

    return tuple(_matching_ports(dut, OUTPUT_PREFIXES).keys())


def zero_inputs(inputs: Bundle) -> dict[str, int]:
    """Return an explicit idle value for every bound input leaf."""

    return {name: 0 for name in input_names(inputs)}
