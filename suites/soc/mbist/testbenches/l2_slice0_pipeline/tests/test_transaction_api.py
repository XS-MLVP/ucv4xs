"""Contract self-checks for the typed L2Slice transaction API.

The scripted stream below exercises launch, phase comparison, response and
ledger settlement without instantiating the native DUT.  These tests therefore
grant no DUT functional or coverage credit.
"""

from dataclasses import FrozenInstanceError
from types import MappingProxyType, SimpleNamespace

import pytest

import suites.soc.mbist.testbenches.l2_slice0_pipeline.env.agent as agent_module
from suites.soc.mbist.testbenches.l2_slice0_pipeline.checker import IncompleteObservations, LeafChecker
from suites.soc.mbist.testbenches.l2_slice0_pipeline.coverage import OUTPUTS
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.agent import L2SliceEnv
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.driver import encode_inputs
from suites.soc.mbist.testbenches.l2_slice0_pipeline.env.monitor import PinSnapshot
from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import (
    ChildResponse,
    Command,
    LeafInputs,
    ObservationId,
    Payload,
    Phase,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

DIRECTORY_WORD = (1 << 147) | 0x175
DATA_STORAGE_WORD = (1 << 136) | 0x25A
MINIMAL_FRAME = LeafInputs(
    command=Command(array=0x1A, request=1),
    directory=ChildResponse(read_data=DIRECTORY_WORD),
    data_storage=ChildResponse(read_data=DATA_STORAGE_WORD),
)
EXPECTED_DIRECTORY = Command(array=0x1A, request=1)
EXPECTED_DATA_STORAGE = Command(array=0, request=1)


def _pin_outputs(directory, data_storage, ack, read_data):
    outputs = {}
    for route, command in ((0, directory), (1, data_storage)):
        prefix = f"toNextPipeline_{route}_"
        outputs.update(
            {
                prefix + "array": command.array,
                prefix + "all": command.broadcast,
                prefix + "req": command.request,
                prefix + "writeen": command.write_enable,
                prefix + "be": command.payload.byte_enable,
                prefix + "addr": command.payload.write_address,
                prefix + "indata": command.payload.write_data,
                prefix + "readen": command.read_enable,
                prefix + "addr_rd": command.payload.read_address,
            }
        )
    outputs["mbist_ack"] = ack
    outputs["mbist_outdata"] = read_data
    return MappingProxyType(outputs)


class _ScriptedAgent:
    """Return pre-frozen monitor snapshots after each typed launch."""

    def __init__(self, snapshots):
        self._snapshots = list(snapshots)
        self.sent = []
        self.received = []

    async def send(self, frame):
        self.sent.append(frame)
        return "stable"

    async def recv(self, name):
        self.received.append(name)
        return SimpleNamespace(event="stable", value=self._snapshots.pop(0))


async def test_minimal_transaction_api_launch_response_and_finish(monkeypatch):
    driven = encode_inputs(MINIMAL_FRAME)
    zero_outputs = MappingProxyType({name: 0 for name in OUTPUTS})
    before = PinSnapshot(0, MappingProxyType(driven), zero_outputs)
    expected_outputs = _pin_outputs(
        EXPECTED_DIRECTORY, EXPECTED_DATA_STORAGE, ack=0, read_data=0
    )
    after = PinSnapshot(1, MappingProxyType(driven), expected_outputs)
    agent = _ScriptedAgent((before, after))
    fake_clock = object()
    clock_calls = []

    async def rising_edge(clock):
        clock_calls.append(("rise", clock))

    async def comb_stable():
        clock_calls.append(("stable", None))
        return "stable"

    async def falling_edge(clock):
        clock_calls.append(("fall", clock))

    monkeypatch.setattr(agent_module, "RisingEdge", rising_edge)
    monkeypatch.setattr(agent_module, "CombStable", comb_stable)
    monkeypatch.setattr(agent_module, "FallingEdge", falling_edge)

    checker = LeafChecker(capture=False)
    api = L2SliceEnv(agent, fake_clock, checker, variant="api-contract")

    response = await api.edge(MINIMAL_FRAME)

    assert agent.sent == [MINIMAL_FRAME]
    assert agent.received == ["leaf", "leaf"]
    assert clock_calls == [
        ("rise", fake_clock),
        ("stable", None),
        ("fall", fake_clock),
    ]
    assert response.identity == ObservationId(
        "api-contract", 0, 1, Phase.EDGE, 2
    )
    assert response.directory == EXPECTED_DIRECTORY
    assert response.data_storage == EXPECTED_DATA_STORAGE
    assert (response.ack, response.read_data) == (0, 0)

    sent_before_finish = list(agent.sent)
    calls_before_finish = list(clock_calls)
    await api.finish()
    assert agent.sent == sent_before_finish
    assert clock_calls == calls_before_finish

    checker.expect(
        ObservationId("api-contract", 0, 1, Phase.WINDOW, 3)
    )
    with pytest.raises(IncompleteObservations, match="unsettled"):
        await api.finish()
    assert agent.sent == sent_before_finish
    assert clock_calls == calls_before_finish


async def test_api_rejects_raw_mapping_before_launch():
    agent = _ScriptedAgent(())
    api = L2SliceEnv(
        agent,
        object(),
        LeafChecker(capture=False),
        variant="api-admission",
    )
    with pytest.raises(TypeError, match="expected LeafInputs"):
        await api.window({"command": Command()})
    assert agent.sent == []


def test_minimal_frame_maps_all_leaf_inputs_explicitly():
    assert encode_inputs(MINIMAL_FRAME) == {
        "reset": 0,
        "mbist_array": 0x1A,
        "mbist_all": 0,
        "mbist_req": 1,
        "mbist_writeen": 0,
        "mbist_readen": 0,
        "mbist_be": 0,
        "mbist_addr": 0,
        "mbist_addr_rd": 0,
        "mbist_indata": 0,
        "toNextPipeline_0_ack": 0,
        "toNextPipeline_0_outdata": DIRECTORY_WORD,
        "toNextPipeline_1_ack": 0,
        "toNextPipeline_1_outdata": DATA_STORAGE_WORD,
    }
    with pytest.raises(FrozenInstanceError):
        MINIMAL_FRAME.reset = 1


def test_api_rejects_unknown_missing_and_illegal_fields():
    with pytest.raises(TypeError, match="unexpected keyword"):
        LeafInputs(command=Command(), extra=0)
    with pytest.raises(TypeError, match="unexpected keyword"):
        Command(array=0x1A, request=1, priority=0)
    with pytest.raises(TypeError, match="unexpected keyword"):
        ChildResponse(ack=0, valid=1)
    with pytest.raises(TypeError, match="read_address"):
        Payload(write_address=0)
    with pytest.raises(TypeError, match="requires array"):
        Command(request=1)
    with pytest.raises(TypeError, match="requires payload"):
        Command(array=0x1A, read_enable=1)
    with pytest.raises(ValueError, match="6-bit"):
        Command(array=1 << 6)
    with pytest.raises(ValueError, match="137-bit"):
        LeafInputs(data_storage=ChildResponse(read_data=1 << 137))
    with pytest.raises(ValueError, match="148-bit"):
        LeafInputs(directory=ChildResponse(read_data=1 << 148))
