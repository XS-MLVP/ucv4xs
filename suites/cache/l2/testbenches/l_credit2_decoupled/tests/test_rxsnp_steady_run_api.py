"""Check one approved steady-RUN SnpShared at the RX SNP leaf."""

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


# Arm IHI 0050E.b, Tables 13-8/13-15 and §§2.5.7–2.5.8, 2.9.1.
# The pinned design binds SrcID to 2. The physical line address 0x81234540
# is carried as Addr[47:3]. Freeze the leaf input and output oracle separately.
SNP_SHARED = Flit.from_fields(
    0x00000000812345404000001D38020,
    qos=0,
    srcID=2,
    txnID=0x3A7,
    fwdNID=0,
    fwdTxnID=0,
    opcode=0x01,
    addr=0x102468A8,
    ns=0,
    doNotGoToSD=0,
    retToSrc=0,
    traceTag=0,
    mpam_perfMonGroup=0,
    mpam_partID=0,
    mpam_mpamNS=0,
)
RUN = 2
GRANT_BUDGET = 4
TAIL_CYCLES = 2


@pytest.mark.api
@pytest.mark.scenario("CASE-GRANT", "CASE-ACCEPT", "CASE-NORMAL")
async def test_snp_shared_uses_prior_credit_in_steady_run(l_credit2_decoupled_native_dut):
    """Compare first presentation and unique handoff with RUN held throughout."""
    # Use the registered native fixture and the same public environment as env.
    # This active-link case closes data obligations via drain(), since finish()
    # also requires the unused source credit balance to reach zero.
    async with open_environment(l_credit2_decoupled_native_dut) as env:
        initial = env.latest
        assert not initial.reset and not initial.grant and not initial.flit_valid
        assert not initial.valid and initial.queue.inflight == 0
        assert env.pending == env.ledger == ()

        for _ in range(GRANT_BUDGET):
            grant = await env.cycle(link_state=RUN, ready=True)
            assert grant.before.link_state == grant.after.link_state == RUN
            assert not grant.flit_driven and not grant.before.valid and not grant.after.valid
            assert grant.offered is grant.accepted is grant.completed is None
            if grant.after.grant:
                assert grant.after.queue.inflight > 0
                break
        else:
            pytest.fail(f"No registered grant within {GRANT_BUDGET} RUN cycles")

        submission = await env.cycle(SNP_SHARED)
        uid = submission.offered
        assert submission.cycle == grant.cycle + 1
        assert submission.before.tick >= grant.after.tick
        assert submission.before.link_state == submission.after.link_state == RUN
        assert submission.flit_driven and submission.before.flit_word == SNP_SHARED.word
        assert submission.ingress_eligible is True
        queue = submission.before.queue
        assert (queue.accept, queue.request, queue.write, queue.read) == (1, 1, 1, 0)
        assert not submission.before.valid
        assert uid is not None and uid.ordinal == 1 and submission.accepted == uid
        assert submission.completed is submission.rejected is submission.zero_removed is None
        assert env.pending == (uid,) and env.ledger == ((uid, "accepted"),)
        assert submission.after.valid and submission.after.fields == SNP_SHARED.fields

        delivery = await env.cycle()
        assert delivery.cycle == submission.cycle + 1
        assert delivery.before.link_state == delivery.after.link_state == RUN
        assert not delivery.flit_driven and delivery.offered is delivery.accepted is None
        assert delivery.before.valid and delivery.before.ready
        assert delivery.before.fields == SNP_SHARED.fields and delivery.before.queue.read == 1
        assert delivery.completed == uid and delivery.zero_removed is None
        assert not delivery.after.valid

        for _ in range(TAIL_CYCLES):
            tail = await env.cycle()
            assert tail.before.link_state == tail.after.link_state == RUN
            assert not tail.flit_driven and not tail.before.valid and not tail.after.valid
            assert tail.offered is tail.accepted is tail.completed is tail.zero_removed is None
            assert (tail.before.queue.write, tail.before.queue.read) == (0, 0)
        # Each tail sample still goes through the ordinary credit and data checks.
        await env.drain(timeout_cycles=0)
        assert env.pending == () and env.ledger == ((uid, "completed"),)
