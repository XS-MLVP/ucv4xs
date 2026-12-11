"""Finite leaf scenarios for ordinary, empty and quiet flit windows."""

import pytest

from .scenario_windows import Windows, packet, run_windows


RETURN_NID_BITS = (2, 3, 5, 6, 7)


def field_windows():
    # Fixed leaf-width vectors with a shared txnID and distinct producer UIDs.
    # The per-field bit patterns distinguish adjacent slices and exercise every
    # named field, including the two opposite MemAttr and MPAM subfield mixes.
    a = packet(
        400, qos=9, tgtID=0x521, srcID=0x345, txnID=0xABC,
        returnNID=0x401, stashNIDValid=1, returnTxnID=0x579,
        opcode=0x46, size=5, addr=0x923456789ABD, ns=1, likelyshared=0,
        allowRetry=1, order=2, pCrdType=9, memAttr_allocate=1,
        memAttr_cacheable=0, memAttr_device=1, memAttr_ewa=0, snpAttr=0,
        lpIDWithPadding=0x9A, snoopMe=1, expCompAck=0, tagOp=2,
        traceTag=1, mpam_perfMonGroup=1, mpam_partID=0x132, mpam_mpamNS=0,
        rsvdc=9,
    )
    control_fields = dict(
        qos=6, tgtID=0x172, srcID=0x612, txnID=0xABC,
        returnNID=0x312, stashNIDValid=0, returnTxnID=0x8C6,
        opcode=0x39, size=2, addr=0x64ABCDEF1234, ns=0, likelyshared=1,
        allowRetry=0, order=1, pCrdType=6, memAttr_allocate=0,
        memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1, snpAttr=1,
        lpIDWithPadding=0x65, snoopMe=0, expCompAck=1, tagOp=1,
        traceTag=0, mpam_perfMonGroup=0, mpam_partID=0x1CD, mpam_mpamNS=1,
        rsvdc=6,
    )
    b = packet(401, **control_fields)
    history = Windows()
    history.start()
    history.preload(2)
    history.send(a, after_ready=True)
    history.cycle(
        ready=True, request=b[0], registered=True, raw=b[1],
        before=(True, True, True), after_ready=False,
    )
    history.cycle()
    history.cycle()

    for pair, bit in enumerate(RETURN_NID_BITS):
        control_uid = 430 + 2 * pair
        changed_fields = control_fields | {"returnNID": control_fields["returnNID"] ^ (1 << bit)}
        control = packet(control_uid, **control_fields)
        variant = packet(control_uid + 1, **changed_fields)
        history.preload(2)
        history.send(control, after_ready=True)
        history.send(variant, after_ready=False)
        history.cycle(raw=variant[1], after_ready=False)
        history.cycle(raw=variant[1], after_ready=False)
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-FIELDS-SEQUENCE")
@pytest.mark.reference_windows(field_windows())
async def test_consecutive_ordinary_flits_preserve_all_request_fields(decoupled2_l_credit_planned_env):
    """Compare full words and the effect of changing one producer field bit."""
    observations = await run_windows(decoupled2_l_credit_planned_env)
    registered_words = {
        observation.request_uid: observation.after.flit
        for observation in observations if observation.accepted
    }
    masks = set()
    for pair, bit in enumerate(RETURN_NID_BITS):
        control_uid = 430 + 2 * pair
        control = registered_words[control_uid]
        variant = registered_words[control_uid + 1]
        assert control == registered_words[401], f"repeat control UID {control_uid} changed"
        # The relation uses neither the RTL packing offsets nor a DUT-derived
        # expected word. Each independently changed input bit contributes once.
        mask = control ^ variant
        assert mask.bit_count() == 1, f"returnNID[{bit}] output XOR {mask:#x}"
        assert mask not in masks, f"returnNID[{bit}] aliases a preceding variant"
        masks.add(mask)
        print(f"returnNID[{bit}] control UID {control_uid}, variant UID {control_uid + 1}, output XOR {mask:#x}")


def empty_windows():
    history = Windows()

    history.start()
    history.preload(1)
    history.send(packet(410), state=3, after_ready=False)
    history.cycle(state=3)
    history.cycle(state=3)

    history.start()
    history.preload(1)
    history.empty(after_ready=False)
    history.cycle(state=3)
    history.cycle(state=3)

    history.start()
    history.cycle(state=3, credit=True, after_ready=True)
    history.empty(after_ready=False)
    history.cycle(state=3)
    history.cycle(state=3)

    history.start()
    history.preload(1)
    history.empty(credit=True, after_ready=True)
    history.empty(after_ready=False)
    history.cycle(state=3)
    history.cycle(state=3)

    # The same one-credit prehistory must stay quiet without a request in
    # encodings 0, 1, and 2. A final ordinary send checks the credit survived.
    history.start()
    history.preload(1)
    history.cycle(state=0, after_ready=False)
    history.cycle(state=1, after_ready=False)
    history.cycle(ready=True, after_ready=True)
    history.send(packet(411), after_ready=False)
    history.cycle()
    history.cycle()
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-EMPTY-ORDINARY")
@pytest.mark.reference_windows(empty_windows())
async def test_state_three_distinguishes_zero_word_request_from_empty_flit(decoupled2_l_credit_planned_env):
    """Separate ordinary and empty zero words using actual valid and the UID ledger."""
    await run_windows(decoupled2_l_credit_planned_env)


def quiet_windows():
    history = Windows()
    history.start()
    history.preload(2)
    a = packet(420, qos=10, addr=(1 << 47) | 5, rsvdc=8)
    b = packet(421, qos=3, addr=6, rsvdc=1)
    history.send(a, after_ready=True)
    for _ in range(3):
        history.cycle(ready=True, raw=a[1], after_ready=True)
    history.send(b, after_ready=False)
    history.cycle(raw=b[1])
    history.cycle(raw=b[1])
    return history.freeze()


@pytest.mark.scenario("SC-FLIT-QUIET")
@pytest.mark.reference_windows(quiet_windows())
async def test_quiet_edges_hold_known_raw_word_until_next_ordinary_flit(decoupled2_l_credit_planned_env):
    """Check flitv separately from the known raw word in bounded quiet windows."""
    await run_windows(decoupled2_l_credit_planned_env)
