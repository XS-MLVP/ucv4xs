"""Fixed answers from the verification spec's independent model samples."""

import pytest

from suites.cache.l2.testbenches.request_arb.transactions import ExpectedCycle, Task


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_ordinary_mshr_completion(request_arb_model):
    """CK-MSHR and CK-BUFFER-READ use a two-edge plan and an empty tail."""
    model = request_arb_model
    model.finish()
    model.offer("M", Task.with_fields("X", mshrTask=1, mshrId=3, set=2, tag=0x12))

    with pytest.raises(ValueError, match=r"^no prior MSHR acceptance to emit$"):
        model.edge(accepted={"M": "X"}, emit_mshr=True)
    assert model.edge(accepted={"M": "X"}, directory_fire=False) == ExpectedCycle(
        accepted={"M"}, directory_fire=False
    )

    with pytest.raises(AssertionError, match=r"^uncompleted planned MSHR UID: 'X'$"):
        model.finish()
    assert model.edge(emit_mshr=True, directory_fire=False, check_buffers=True) == ExpectedCycle(
        emitted="X", directory_fire=False, check_buffers=True
    )

    with pytest.raises(ValueError, match=r"^no prior MSHR acceptance to emit$"):
        model.edge(emit_mshr=True)
    assert (model.edge(), model.edge()) == (ExpectedCycle(), ExpectedCycle())
    model.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_sink_and_mshr_dual_admission(request_arb_model):
    """CK-SINK and CK-MSHR allow one Sink handoff while capturing an empty slot."""
    model = request_arb_model
    sink = Task.with_fields("S-1", channel=1, set=4, tag=0x123)
    mshr = Task.with_fields("M-1", channel=1, mshrTask=1, set=4, tag=0x456, mshrId=9)
    model.offer("A", sink)
    model.offer("M", mshr)

    accepted = model.edge(
        accepted={"A": sink.uid, "M": mshr.uid}, directory_fire=False
    )
    assert accepted == ExpectedCycle(
        accepted={"A", "M"}, emitted=sink.uid, directory_fire=False
    )
    with pytest.raises(AssertionError, match=r"^uncompleted planned MSHR UID: 'M-1'$"):
        model.finish()

    asserted_cycle = model.edge(emit_mshr=True, directory_fire=False)
    assert asserted_cycle == ExpectedCycle(
        emitted=mshr.uid, directory_fire=False
    )
    model.finish()


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_two_sink_handoffs_rejected_without_commit(request_arb_model):
    """A wrong double-accept plan must fail before consuming either source."""
    model = request_arb_model
    b = Task.with_fields("B-1", channel=2, tag=0x201)
    c = Task.with_fields("C-1", channel=4, tag=0x301)
    model.offer("B", b)
    model.offer("C", c)

    with pytest.raises(ValueError, match=r"^edge plans more than one local handoff$"):
        model.edge(accepted={"B": b.uid, "C": c.uid})
    with pytest.raises(AssertionError, match=r"^unaccepted planned UIDs:"):
        model.finish()
    model.reset()
    model.finish()


def assert_replacement_handoffs(emissions):
    assert emissions == (None, None, "X", None, "Y", None, None), "MSHR handoff sequence"


@pytest.mark.selftest
@pytest.mark.modelcheck
@pytest.mark.parametrize(
    ("new_tag", "new_mshr_id"),
    [
        pytest.param(0x12, 3, id="same-address-and-id"),
        pytest.param(0x12, 4, id="same-address"),
        pytest.param(0x13, 3, id="same-id"),
    ],
)
def test_mshr_same_edge_replacement(request_arb_model, new_tag, new_mshr_id):
    """S-MSHR-SLOT keeps the old UID for this edge and the new UID for later."""
    model = request_arb_model
    model.finish()
    old = Task.with_fields(
        "X", mshrTask=1, channel=1, opcode=1, mshrId=3, set=2, tag=0x12, sourceId=0x11
    )
    new = Task.with_fields(
        "Y", mshrTask=1, channel=1, opcode=1, mshrId=new_mshr_id,
        set=2, tag=new_tag, sourceId=0x22
    )

    model.offer("M", old)
    captured = model.edge(accepted={"M": "X"})
    assert captured == ExpectedCycle(accepted={"M"})

    model.offer("M", new)
    waiting = model.edge()
    assert waiting == ExpectedCycle()

    with pytest.raises(ValueError, match=r"^acceptance does not match waiting UID for 'M': 'X'$"):
        model.edge(accepted={"M": "X"}, emit_mshr=True)
    with pytest.raises(ValueError, match=r"^cannot accept a new MSHR while the old UID is pending$"):
        model.edge(accepted={"M": "Y"})
    replaced = model.edge(accepted={"M": "Y"}, emit_mshr=True)
    assert replaced == ExpectedCycle(accepted={"M"}, emitted="X")

    with pytest.raises(AssertionError, match=r"^uncompleted planned MSHR UID: 'Y'$"):
        model.finish()
    same_bank_wait = model.edge()
    assert same_bank_wait == ExpectedCycle()
    emitted = model.edge(emit_mshr=True)
    assert emitted == ExpectedCycle(emitted="Y")
    first_idle, second_idle = model.edge(), model.edge()
    assert (first_idle, second_idle) == (ExpectedCycle(), ExpectedCycle())
    model.finish()

    edges = (captured, waiting, replaced, same_bank_wait, emitted, first_idle, second_idle)
    assert_replacement_handoffs(tuple(edge.emitted for edge in edges))
    with pytest.raises(AssertionError, match="MSHR handoff sequence"):
        assert_replacement_handoffs((None, None, "Y", None, "Y", None, None))
    with pytest.raises(AssertionError, match="MSHR handoff sequence"):
        assert_replacement_handoffs((None, None, "X", None, None, None, None))


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reset_cancels_both_mshr_obligations(request_arb_model):
    """S-RESET-CLEAR cancels an accepted UID and a waiting UID together."""
    model = request_arb_model
    model.finish()
    model.offer("M", Task.with_fields("X", mshrTask=1, mshrId=3))
    assert model.edge(accepted={"M": "X"}) == ExpectedCycle(accepted={"M"})
    model.offer("M", Task.with_fields("Y", mshrTask=1, mshrId=3))

    with pytest.raises(AssertionError, match=r"^unaccepted planned UIDs: \['Y'\]$"):
        model.finish()
    model.reset()
    model.finish()
    assert model.edge() == ExpectedCycle()

    for uid in ("X", "Y"):
        with pytest.raises(ValueError, match=rf"^UID already planned: '{uid}'$"):
            model.offer("M", Task.with_fields(uid, mshrTask=1, mshrId=3))
    with pytest.raises(ValueError, match=r"^acceptance does not match waiting UID for 'M': 'Y'$"):
        model.edge(accepted={"M": "Y"})
    with pytest.raises(ValueError, match=r"^no prior MSHR acceptance to emit$"):
        model.edge(emit_mshr=True)

    model.offer("M", Task.with_fields("Z", mshrTask=1, mshrId=3))
    assert model.edge(accepted={"M": "Z"}) == ExpectedCycle(accepted={"M"})
    assert model.edge(emit_mshr=True) == ExpectedCycle(emitted="Z")
    model.finish()
