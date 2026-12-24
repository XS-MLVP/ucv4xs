"""Dynamic characterization probe for static candidate S-RESET-PAYLOAD-1.

This file is not a new acceptance scenario. It exists only to discriminate the
hypothesis recorded in ``docs/reviews/FltWbDataPath-static-review.md``
(candidate S-RESET-PAYLOAD-1): the payload latch block (RTL lines 155-188) is
sensitive only to ``posedge clock``, so a clock edge while ``reset`` is high and
a source has ``wen=1`` still updates ``out_wb0_N_pdest/data`` even though the
asynchronous reset clears ``out_wb0_N_wen``.

A PASS here means the structural hypothesis was observed: the payload followed
the clock-driven latch under reset. It is not a claim that this value is a
functional writeback. The confirmed contract only constrains the registered
``wen`` during reset, and the independent source
(``FltWbDataPath_RTL/FltWbDataPath.md``: "wen=0 时 pdest/data 不具意义" and
CASE-RECOVERY "复位期间 payload 不被使用") does not require the payload to
freeze while a reset-period clock edge is applied.
"""

import pytest

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.transaction import SourceRequest


@pytest.mark.scenario("S-RESET-PAYLOAD-HOLD")
async def test_probe_reset_high_with_valid_source_updates_payload(flt_wb_data_path__env):
    """S-RESET-PAYLOAD-1 probe: reset high + source wen=1 on one clock edge.

    Establish a known payload in slot1 (eu1_1) with reset released, then assert
    ``reset`` and drive a new valid payload on the same source before one
    acceptance edge. The reset clears ``wen``; the payload latch is clock
    sensitive, so the probe expects the new payload. A different payload would
    refute the hypothesis.
    """
    env = flt_wb_data_path__env
    await env.reset()
    old_pdest, old_data = 0x11, 0x1111_1111_1111_1111
    env.clear_inputs()
    env.emit(SourceRequest("eu1_1", 1, old_pdest, old_data))
    await env.accept(2)
    established = env.registered(1)
    assert (established.wen, established.pdest, established.data) == (
        1,
        old_pdest,
        old_data,
    )

    new_pdest, new_data = 0x22, 0x2222_2222_2222_2222
    env.clear_inputs()
    env.emit(SourceRequest("eu1_1", 1, new_pdest, new_data))
    env.ports.drive_reset(1)
    env._reset_active = True
    # Two falling snapshots are needed: the driver write reaches the DUT at the
    # second posedge while reset is still held high (same latency the normal
    # establish path absorbs with accept(2)).
    await env.accept(2)
    observed = env.registered(1)

    assert observed.wen == 0, "reset must clear the registered wen"
    assert (observed.pdest, observed.data) == (new_pdest, new_data), (
        "S-RESET-PAYLOAD-1 hypothesis refuted: payload did not follow the "
        "clock-driven latch under reset"
    )

    env.ports.drive_reset(0)
    env.clear_inputs()
    await env.accept(1)
    env._reset_active = False
    status = await env.finish()
    assert status.failed == 0, f"direct comparison failed: {status!r}"
