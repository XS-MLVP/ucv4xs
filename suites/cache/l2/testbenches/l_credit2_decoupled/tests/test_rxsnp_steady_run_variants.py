"""Check independently allocated, single-flit SnpShared transfers in steady RUN."""

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


# Arm IHI 0050E.b, §§2.5.7–2.5.8, 2.9.1, 14.2.1 and Tables 13-8/13-15.
# The pinned sender binds SrcID to 2. The remaining optional fields
# are neutral. Each raw word and its fourteen expectations are fixed literals.
SNP_SHARED_VARIANTS = (
    pytest.param(
        Flit.from_fields(
            0x00000000812305404000004328020,  # Physical line 0x81230540
            qos=0, srcID=2, txnID=0x865, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x102460A8, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-81230540",
    ),
    pytest.param(
        Flit.from_fields(
            0x0000000083E365404000003CD0020,  # Physical line 0x83E36540
            qos=0, srcID=2, txnID=0x79A, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x107C6CA8, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-83e36540",
    ),
    pytest.param(
        Flit.from_fields(
            0x00000000BFFFFFC04000002590020,  # Physical line 0xBFFFFFC0
            qos=0, srcID=2, txnID=0x4B2, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x17FFFFF8, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-bfffffc0",
    ),
    pytest.param(
        Flit.from_fields(
            0x00000000C12345404000000AE8020,  # Physical line 0xC1234540
            qos=0, srcID=2, txnID=0x15D, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x182468A8, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-c1234540",
    ),
    # The high-PA approval binds these three addresses to the pinned PMEM
    # configuration. Each variant changes one address bit from the control.
    pytest.param(
        Flit.from_fields(
            0x00000000800020004000000908020,  # Physical line 0x000080002000
            qos=0, srcID=2, txnID=0x121, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x000010000400, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-000080002000",
    ),
    pytest.param(
        Flit.from_fields(
            0x00000008800020004000000910020,  # Physical line 0x000880002000
            qos=0, srcID=2, txnID=0x122, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x000110000400, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-000880002000",
    ),
    pytest.param(
        Flit.from_fields(
            0x00000040800020004000000918020,  # Physical line 0x004080002000
            qos=0, srcID=2, txnID=0x123, fwdNID=0, fwdTxnID=0, opcode=0x01,
            addr=0x000810000400, ns=0, doNotGoToSD=0, retToSrc=0, traceTag=0,
            mpam_perfMonGroup=0, mpam_partID=0, mpam_mpamNS=0,
        ),
        id="line-004080002000",
    ),
)
RUN = 2
GRANT_BUDGET = 4
TAIL_CYCLES = 2


@pytest.mark.api
@pytest.mark.scenario("CASE-GRANT", "CASE-ACCEPT", "CASE-NORMAL")
@pytest.mark.parametrize("flit", SNP_SHARED_VARIANTS)
async def test_snp_shared_address_and_txn_variants_in_steady_run(l_credit2_decoupled_native_dut, flit):
    """Check one offer, first presentation, and one completed UID per reset."""
    async with open_environment(l_credit2_decoupled_native_dut) as env:
        initial = env.latest
        assert not initial.reset and not initial.grant and not initial.flit_valid
        assert not initial.valid and initial.queue.inflight == 0
        assert env.pending == env.ledger == ()

        for _ in range(GRANT_BUDGET):
            credit = await env.cycle(link_state=RUN, ready=True)
            assert credit.before.link_state == credit.after.link_state == RUN
            assert not credit.flit_driven and not credit.before.valid and not credit.after.valid
            assert credit.offered is credit.accepted is credit.completed is None
            if credit.after.grant:
                assert credit.after.queue.inflight > 0
                break
        else:
            pytest.fail(f"No registered L-credit within {GRANT_BUDGET} RUN cycles")

        accept = await env.cycle(flit)
        uid = accept.offered
        assert accept.cycle == credit.cycle + 1 and accept.before.tick == credit.after.tick
        assert accept.before.link_state == accept.after.link_state == RUN
        assert accept.before.grant and accept.before.queue.inflight > 0
        assert accept.flit_driven and accept.before.flit_valid
        assert accept.before.flit_word == flit.word and accept.ingress_eligible is True
        queue = accept.before.queue
        assert (queue.accept, queue.request, queue.write, queue.read) == (1, 1, 1, 0)
        assert not accept.before.valid
        assert uid is not None and uid.ordinal == 1 and accept.accepted == uid
        assert accept.completed is accept.rejected is accept.zero_removed is None
        assert env.pending == (uid,) and env.ledger == ((uid, "accepted"),)
        assert accept.after.valid and accept.after.fields == flit.fields

        delivery = await env.cycle()
        assert delivery.cycle == accept.cycle + 1
        assert delivery.before.link_state == delivery.after.link_state == RUN
        assert not delivery.flit_driven and delivery.offered is delivery.accepted is None
        assert delivery.before.valid and delivery.before.ready and delivery.before.queue.read == 1
        assert delivery.before.fields == flit.fields
        assert delivery.completed == uid and delivery.rejected is delivery.zero_removed is None
        assert not delivery.after.valid

        for _ in range(TAIL_CYCLES):
            tail = await env.cycle()
            assert tail.before.link_state == tail.after.link_state == RUN
            assert not tail.flit_driven and not tail.before.valid and not tail.after.valid
            assert tail.offered is tail.accepted is tail.completed is tail.zero_removed is None
            assert (tail.before.queue.write, tail.before.queue.read) == (0, 0)

        await env.drain(timeout_cycles=0)
        assert env.pending == () and env.ledger == ((uid, "completed"),)
        assert not env.missing_observations, env.missing_observations
