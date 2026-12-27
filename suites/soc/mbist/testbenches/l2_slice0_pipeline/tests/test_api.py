"""Basic typed-API scenarios on the registered native L2Slice DUT.

The leaf exposes persistent command levels and child return levels rather than
a ready/valid accept or hardware completion interface.  These cases therefore
check actual pin emission, the first E-/E+ or W response at each contract
point, and observation-ledger settlement without claiming target acceptance.
"""

from dataclasses import replace

import pytest

from suites.soc.mbist.testbenches.l2_slice0_pipeline.transactions import (
    ChildResponse,
    Command,
    LeafInputs,
    LeafObservation,
    ObservationId,
    Payload,
    Phase,
)


@pytest.mark.api
@pytest.mark.scenario(
    "SC-RESET-RECOVER",
    "SC-SELECT-RANGE",
    "SC-PAYLOAD-WIDTH",
    "SC-RETURN-SWAP",
    "SC-ACK-QUAL",
    "SC-ACK-PHASE",
)
async def test_fixed_leaf_history(l2_slice0_pipeline_env, request):
    """Check a hand-calculated history through reset, windows, edges, and finish."""
    directory_word = (1 << 147) | 0x175
    data_storage_word = (1 << 136) | 0x25A
    directory_input = LeafInputs(
        command=Command(
            array=0x1A,
            request=1,
            write_enable=1,
            read_enable=1,
            payload=Payload(0x16A5, 0x1A39, 0xA5, directory_word),
        ),
        directory=ChildResponse(read_data=directory_word),
        data_storage=ChildResponse(read_data=data_storage_word),
    )
    data_storage_input = replace(
        directory_input,
        command=replace(directory_input.command, array=0x1B),
    )
    quiet = replace(data_storage_input, command=Command())
    one_ack = replace(
        quiet,
        directory=replace(quiet.directory, ack=1),
    )

    def expected(edge, phase, occurrence, directory, data_storage, ack, read_data):
        identity = ObservationId(
            request.node.nodeid,
            1,
            edge,
            phase,
            occurrence,
        )
        return LeafObservation(
            identity,
            directory,
            data_storage,
            ack,
            read_data,
        )

    idle = Command()
    asserted, released = await l2_slice0_pipeline_env.reset()
    assert asserted == expected(
        0,
        Phase.WINDOW,
        1,
        idle,
        idle,
        0,
        None,
    )
    assert released == expected(
        0,
        Phase.WINDOW,
        2,
        idle,
        idle,
        0,
        None,
    )
    assert await l2_slice0_pipeline_env.window(directory_input) == expected(
        0,
        Phase.WINDOW,
        3,
        idle,
        idle,
        0,
        None,
    )

    directory_selected = Command(
        array=0x1A,
        request=1,
        write_enable=1,
        read_enable=1,
        payload=Payload(0x2A5, 0x239, 0xA5, directory_word),
    )
    data_storage_unselected = Command(
        array=0,
        request=1,
        payload=Payload(0, 0, 1, 0x175),
    )
    assert await l2_slice0_pipeline_env.edge(directory_input) == expected(
        1,
        Phase.EDGE,
        5,
        directory_selected,
        data_storage_unselected,
        0,
        0,
    )

    directory_unselected = Command(
        array=0,
        request=1,
        payload=Payload(0, 0, 0xA5, directory_word),
    )
    data_storage_selected = Command(
        array=0x1B,
        request=1,
        write_enable=1,
        read_enable=1,
        payload=Payload(0x16A5, 0x1A39, 1, 0x175),
    )
    assert await l2_slice0_pipeline_env.edge(data_storage_input) == expected(
        2,
        Phase.EDGE,
        7,
        directory_unselected,
        data_storage_selected,
        0,
        directory_word,
    )
    assert await l2_slice0_pipeline_env.edge(data_storage_input) == expected(
        3,
        Phase.EDGE,
        9,
        directory_unselected,
        data_storage_selected,
        0,
        data_storage_word,
    )

    assert await l2_slice0_pipeline_env.window(quiet) == expected(
        3,
        Phase.WINDOW,
        10,
        directory_unselected,
        data_storage_selected,
        0,
        data_storage_word,
    )
    assert await l2_slice0_pipeline_env.window(one_ack) == expected(
        3,
        Phase.WINDOW,
        11,
        directory_unselected,
        data_storage_selected,
        1,
        data_storage_word,
    )
    assert await l2_slice0_pipeline_env.edge(one_ack) == expected(
        4,
        Phase.EDGE,
        13,
        replace(directory_unselected, request=0),
        replace(data_storage_selected, request=0),
        0,
        data_storage_word,
    )

    await l2_slice0_pipeline_env.finish()
