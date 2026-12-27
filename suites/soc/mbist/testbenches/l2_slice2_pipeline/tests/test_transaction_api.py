"""Admission and lifecycle self-checks for the typed L2Slice_2 transaction API.

These focused controls prove constructor/planning rejection and the explicit
API boundaries.  They are not functional DUT scenarios and do not establish a
product transaction's acceptance, response validity, or completion.
"""

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import (
    ChildResponse,
    CompletionReceipt,
    IDLE_COMMAND,
    IDLE_INPUTS,
    IDLE_RESPONSE,
    Inputs,
    Outputs,
    ParentCommand,
    RequestIssue,
    ResponseLevel,
    TransactionContractError,
    WindowObservation,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _outputs() -> Outputs:
    return Outputs(IDLE_COMMAND, IDLE_COMMAND, ack=0, outdata=0)


def _observation(
    ordinal: int,
    phase: str,
    *,
    edge: int = 2,
    half_tick: int = 3,
    inputs: Inputs = IDLE_INPUTS,
    outputs: Outputs | None = None,
) -> WindowObservation:
    return WindowObservation(
        ordinal,
        edge,
        half_tick << 32,
        phase,
        0,
        inputs,
        _outputs() if outputs is None else outputs,
    )


def test_transaction_constructors_reject_missing_unknown_and_out_of_range_fields():
    """Typed fields use exact names, integer types, and native leaf widths."""
    with pytest.raises(TypeError):
        ParentCommand(
            all=0,
            req=0,
            writeen=0,
            be=0,
            addr=0,
            indata=0,
            readen=0,
            addr_rd=0,
        )
    with pytest.raises(TypeError):
        ParentCommand(0, 0, 0, 0, 0, 0, 0, 0, 0, unexpected=0)

    for bad in (
        lambda: ParentCommand(0x80, 0, 0, 0, 0, 0, 0, 0, 0),
        lambda: ParentCommand(0, True, 0, 0, 0, 0, 0, 0, 0),
        lambda: ParentCommand(0, 0, 0, 0, 0, 1 << 13, 0, 0, 0),
        lambda: ParentCommand(0, 0, 0, 0, 0, 0, 1 << 148, 0, 0),
        lambda: Inputs(
            IDLE_COMMAND,
            IDLE_RESPONSE,
            ChildResponse(0, 1 << 137),
        ),
        lambda: Outputs(
            ParentCommand(1 << 6, 0, 0, 0, 0, 0, 0, 0, 0),
            IDLE_COMMAND,
            0,
            0,
        ),
        lambda: Outputs(
            IDLE_COMMAND,
            ParentCommand(0, 0, 0, 0, 0, 0, 1 << 137, 0, 0),
            0,
            0,
        ),
        lambda: Outputs(IDLE_COMMAND, IDLE_COMMAND, 2, 0),
        lambda: Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, 1 << 148),
    ):
        with pytest.raises(TransactionContractError):
            bad()

    with pytest.raises(TypeError):
        ResponseLevel(1, 2, 4 << 32, "POST", 0, 0, valid="observed")
    with pytest.raises(TransactionContractError):
        CompletionReceipt(0)


def test_window_plan_requires_exact_input_and_output_fields():
    """A planned expectation cannot silently omit or add a physical field."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.checker import WindowPlan
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import input_levels, output_levels

    inputs = input_levels(IDLE_INPUTS, 0)
    outputs = output_levels(_outputs())

    WindowPlan("PRE", inputs, outputs)

    missing_output = dict(outputs)
    missing_output.pop("mbist_ack")
    with pytest.raises(ValueError, match="missing=\\['mbist_ack'\\]"):
        WindowPlan("PRE", inputs, missing_output)

    extra_output = dict(outputs, unexpected_output=0)
    with pytest.raises(ValueError, match="extra=\\['unexpected_output'\\]"):
        WindowPlan("PRE", inputs, extra_output)

    missing_input = dict(inputs)
    missing_input.pop("mbist_req")
    with pytest.raises(ValueError, match="missing=\\['mbist_req'\\]"):
        WindowPlan("PRE", missing_input, outputs)

    with pytest.raises(TransactionContractError):
        WindowPlan("BAD", inputs, outputs)
    with pytest.raises(TransactionContractError):
        WindowPlan("PRE", inputs, dict(outputs, mbist_ack=2))


async def test_request_issue_separates_emission_acceptance_and_response_level():
    """Lifecycle result objects never turn observation into product completion."""
    pre = _observation(1, "PRE", half_tick=3)
    post = _observation(2, "POST", half_tick=4)
    issue = RequestIssue(pre, post)

    assert issue.emitted == IDLE_INPUTS
    assert issue.acceptance == "not-observable"
    assert issue.response.phase == "POST"
    assert issue.response.valid == "not-observable"
    assert issue.response.identity == "not-observable"

    wrong_edge = _observation(2, "POST", edge=3, half_tick=4)
    with pytest.raises(TransactionContractError, match="one edge"):
        RequestIssue(pre, wrong_edge)

    changed_input = Inputs(
        ParentCommand(1, 0, 0, 0, 0, 0, 0, 0, 0),
        IDLE_RESPONSE,
        IDLE_RESPONSE,
    )
    changed = _observation(2, "POST", half_tick=4, inputs=changed_input)
    with pytest.raises(TransactionContractError, match="inputs changed"):
        RequestIssue(pre, changed)


async def test_public_api_rejects_bad_types_before_touching_drivers():
    """Public methods validate typed transactions before planning or driving."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.agent import L2SliceAgent

    class UntouchedDriver:
        def drive(self, values):
            raise AssertionError("driver was touched")

        async def send(self, values):
            raise AssertionError("driver was touched")

    drivers = {
        owner: UntouchedDriver()
        for owner in ("parent", "child0", "child1", "reset")
    }
    agent = L2SliceAgent(drivers, None, None, object(), None)
    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)

    with pytest.raises(TypeError, match="typed Inputs"):
        await agent.issue_request(object(), before=idle, after=idle)
    with pytest.raises(TypeError, match="typed Inputs"):
        await agent.issue_request(IDLE_INPUTS, before=object(), after=idle)
    with pytest.raises(TransactionContractError, match="actual transition"):
        await agent.set_reset(False, expected=idle)

    with pytest.raises(AssertionError, match="No observation windows were checked"):
        agent.finish()
    assert not hasattr(agent, "step")


async def test_native_api_boundaries_and_completion_receipt(l2_slice2_pipeline_env, record_property):
    """Use only typed API calls on the real environment and settle the ledger."""
    from dataclasses import asdict

    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    async with l2_slice2_pipeline_env as agent:
        issue = await agent.issue_request(IDLE_INPUTS, before=idle, after=idle)
        response = await agent.observe_response_level(IDLE_INPUTS, expected=idle)
        receipt = agent.finish()

    assert issue.acceptance == "not-observable"
    assert issue.emitted == IDLE_INPUTS
    assert issue.response.valid == "not-observable"
    assert issue.response.identity == "not-observable"
    assert response.phase == "MID"
    assert response.valid == "not-observable"
    assert response.identity == "not-observable"
    assert receipt == CompletionReceipt(3)
    assert receipt.scope == "observation-ledger-only"
    assert receipt.product_completion == "not-proven"

    record_property("api_lifecycle", asdict(receipt))
    record_property(
        "api_response_boundary",
        {
            "phase": response.phase,
            "ack": response.ack,
            "has_outdata": response.outdata is not None,
            "valid": response.valid,
            "identity": response.identity,
        },
    )
