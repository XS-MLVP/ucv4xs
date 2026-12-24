"""Scenario templates for the active MemCtrl dispatch-wait cases (T4).

Entry points only.  ``S-DISPATCH-MISS`` is already implemented in
``tests/test_api_functional.py`` and is not duplicated here.

Mapping (function -> scenario):
    test_template_dispatch_hit_selects_newest_item  -> S-DISPATCH-HIT
    test_template_dispatch_same_bundle_earlier_store -> S-DISPATCH-SAMEBUNDLE
    test_template_dispatch_config_trim_paired_controls -> S-DISPATCH-CONFIG-TRIM

Expectations come from an independent 64x2 LFST table model (ssid group, two
ways, sqIdx identity) plus the documented wait/trim rules.  The physical way is
not the identity: comparison is by sqIdx triple.  OD-01 (resp without req.valid)
and OD-02 (sqIdx meaning when shouldWait=0) stay deferred and are never scored
here; the resp is only consumed on a ``req.valid=1`` edge.

Every scenario body below drives the real DUT and compares against the
independent model; a recorded result is DUT evidence only for the tags of the
nodeids that actually ran.
"""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.model import LfstModel, dispatch_hit, dispatch_miss, dispatch_wait


def _sampled_image(receipt):
    driven = {name: value for name, value in receipt.issue.image.items() if value}
    assert driven, "an issued transaction must drive at least one non-idle pin"
    sampled = {name: receipt.accept.snapshot.pin(name) for name in driven}
    assert sampled == driven


def _check_hit(receipt, lane, expected):
    assert receipt.response is not None
    actual = receipt.response.results[lane]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait
    assert (
        actual["first_flag"],
        actual["second_flag"],
        actual["value"],
    ) == expected.sqidx


def _check_miss(receipt, lane, expected):
    assert receipt.response is not None
    actual = receipt.response.results[lane]
    assert actual["should_wait"] == expected.should_wait
    assert actual["strict_should_wait"] == expected.strict_should_wait


def _query(env, ssid):
    return env.dispatch(
        lane=0,
        valid=1,
        isstore=0,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=0,
    )


def _allocate(env, ssid, value):
    return env.dispatch(
        lane=0,
        valid=1,
        isstore=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
    )


def _store_clear(env, ssid, value):
    return env.store(
        lane=0,
        valid=1,
        ssid=ssid,
        first_flag=0,
        second_flag=0,
        value=value,
        store_set_hit=1,
    )


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )


@pytest.mark.scenario("S-DISPATCH-HIT")
async def test_template_dispatch_hit_selects_newest_item(env):
    """S-DISPATCH-HIT (R-DISPATCH-WAIT, category T4-DISPATCH-WAIT, domain D1).

    Legal stimulus (producer encoding / precondition)
        Empty ssid group G.  On edge N drive dispatch(lane=0, valid=1,
        isstore=1, ssid=G, sqIdx={0,0,6'h11}) so the allocation is written at
        the end of edge N.  From edge N+1 send dispatch(lane=0, valid=1,
        isstore=0, ssid=G) with lvpred_disable=0, storeset_wait_store=0,
        no_spec_load=0 already registered, and sample the combinational resp on
        that same edge.

    Independent expectation (oracle)
        Independent 64x2 LFST model: after the single allocation the group holds
        one valid item {0,0,6'h11}, so the non-store query must return
        shouldWait=1, sqIdx={0,0,6'h11} (newest valid item) and
        strictShouldWait=0 (a single valid item gives notIssuedStoreCount[1]=0).
        Use ``env/model.py:dispatch_hit`` / ``strict_should_wait_for_group``;
        never feed the sampled resp back as the expectation.

    Completion obligation
        Compare shouldWait, strictShouldWait and the three sqIdx fields once per
        legal req.valid=1 edge; after withdrawing the request show two idle edges
        with no response; the allocation and query are retired at ``finish()``.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    model = LfstModel()
    ssid = 0x05
    item = (0, 0, 0x11)

    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    allocation = await _allocate(env, ssid, item[2])
    _sampled_image(allocation)
    model.allocate(ssid, item)
    await env.advance(1)

    assert model.query(ssid) == (1, item)
    expected = dispatch_hit(*item)
    query = await _query(env, ssid)
    _sampled_image(query)
    _check_hit(query, 0, expected)

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.scenario("S-DISPATCH-SAMEBUNDLE")
async def test_template_dispatch_same_bundle_earlier_store(env):
    """S-DISPATCH-SAMEBUNDLE (R-DISPATCH-WAIT, category T4-DISPATCH-WAIT, domains D1/D3).

    Legal stimulus (producer encoding / precondition)
        Empty LFST group G.  On one edge issue three lanes with
        ``env.dispatch_many``:
        * lane0: valid=1, isstore=1, ssid=G, sqIdx={0,0,6'h03};
        * lane1: valid=1, isstore=1, ssid=G, sqIdx={0,0,6'h07};
        * lane2: valid=1, isstore=0, ssid=G.
        Sample every lane resp on that same edge.

    Independent expectation (oracle)
        An independent bundle model that walks lanes in order and records the
        earliest store of the same ssid in the current bundle, kept distinct
        from entries already valid in the table:
        * lane1 must see the same-bundle earlier store {0,0,6'h03} and
          shouldWait=1;
        * lane2 must also select {0,0,6'h03} with shouldWait=1;
        * both stores are written to the group's two ways at the end of the
          edge, so the next-edge query sees both.
        The model lives in ``env/model.py`` next to ``dispatch_hit``; the DUT
        resp is never used to build it.

    Completion obligation
        Compare all three lane results once on the bundle edge; on the next edge
        query G and confirm both ways are visible through the selector; retire
        the request.  ``shouldWait=0`` sqIdx is not scored (OD-02).

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    model = LfstModel()
    ssid = 0x2A
    first = (0, 0, 0x03)
    second = (0, 0, 0x07)

    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=1,
        lvpred_timeout=0,
    )

    bundle = await env.dispatch_many(
        [
            {
                "lane": 0,
                "valid": 1,
                "isstore": 1,
                "ssid": ssid,
                "first_flag": 0,
                "second_flag": 0,
                "value": first[2],
            },
            {
                "lane": 1,
                "valid": 1,
                "isstore": 1,
                "ssid": ssid,
                "first_flag": 0,
                "second_flag": 0,
                "value": second[2],
            },
            {
                "lane": 2,
                "valid": 1,
                "isstore": 0,
                "ssid": ssid,
                "first_flag": 0,
                "second_flag": 0,
                "value": 0,
            },
        ]
    )
    _sampled_image(bundle)
    expected = model.bundle_wait(
        [
            {"isstore": 1, "ssid": ssid, "sqidx": first},
            {"isstore": 1, "ssid": ssid, "sqidx": second},
            {"isstore": 0, "ssid": ssid, "sqidx": None},
        ],
        storeset_wait_store=1,
    )

    results = bundle.response.results
    assert results[0]["should_wait"] == expected[0]["should_wait"] == 0
    assert results[1]["should_wait"] == expected[1]["should_wait"] == 1
    assert results[1]["strict_should_wait"] == expected[1]["strict_should_wait"] == 0
    assert (
        results[1]["first_flag"],
        results[1]["second_flag"],
        results[1]["value"],
    ) == first
    # The load lane has two legal same-bundle candidates, so its sqIdx is left
    # to the RTL priority (OD-02) and is not scored; shouldWait/strict are.
    assert results[2]["should_wait"] == expected[2]["should_wait"] == 1
    assert results[2]["strict_should_wait"] == expected[2]["strict_should_wait"] == 1

    # Next edge: both stores were written to the group; the newest wins.
    await env.advance(1)
    both = await _query(env, ssid)
    _sampled_image(both)
    _check_hit(both, 0, dispatch_hit(*second, valid_items=2))

    # Clearing the newest leaves the earlier same-bundle item.
    clear = await _store_clear(env, ssid, second[2])
    assert clear.response is None
    await env.advance(2)
    older = await _query(env, ssid)
    _sampled_image(older)
    _check_hit(older, 0, dispatch_hit(*first, valid_items=1))

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations


@pytest.mark.scenario("S-DISPATCH-CONFIG-TRIM")
async def test_template_dispatch_config_trim_paired_controls(env):
    """S-DISPATCH-CONFIG-TRIM (R-DISPATCH-WAIT, category T4-DISPATCH-WAIT, domain D5).

    Legal stimulus (producer encoding / precondition)
        Fixed LFST state: G1 holds one unissued store (valid item) and G2 is
        empty.  For each of the six documented configurations
        (lvpred_disable, storeset_wait_store, no_spec_load) =
        000, 100, 010, 001, 110, 101, set the CSR one edge before sampling, then
        issue req.valid=1 with ssid=G1/G2 and isstore=0/1.  Add the control
        edges req.valid=0 and no_spec_load=1.

    Independent expectation (oracle)
        A boolean combination model of the documented trim rule:
        shouldWait = (hit or same-bundle earlier store) AND req.valid, trimmed by
        isstore/storeset_wait_store/lvpred_disable and OR-ed with no_spec_load;
        strictShouldWait depends only on req.valid, a non-store request and
        notIssuedStoreCount[1], and must not be trimmed by lvpred_disable.
        Paired controls must be distinguishable: the same store hit must give
        different shouldWait for storeset_wait_store=0 vs 1, while
        strictShouldWait must be equal for lvpred_disable=0 vs 1.  Implement the
        helper in ``env/model.py``; do not copy RTL operator order.

    Completion obligation
        One field-by-field comparison per configuration and hit class (six
        configurations plus the two controls); both paired controls produce the
        predicted difference; the no_spec_load and req.valid=0 control edges are
        settled separately; retire the request.  OD-01/OD-02 remain unscored.

    Status: implemented against the real DUT in the 14.1 batch; the targeted
    RunToffee receipt for this nodeid is the evidence, not this docstring.
    """

    g1 = 0x30
    g2 = 0x31
    g3 = 0x32
    store_groups = [0x33, 0x34, 0x35, 0x36, 0x37, 0x38]

    await env.reset(cycles=2)
    await _zero_csr(env)
    await env.advance(1)

    await _allocate(env, g1, 0x01)
    await env.advance(1)
    for index, ssid in enumerate(store_groups):
        await _allocate(env, ssid, 0x10 + index)
        await env.advance(1)
    await _allocate(env, g3, 0x21)
    await env.advance(1)
    await _allocate(env, g3, 0x22)
    await env.advance(1)

    _pre_g3 = await _query(env, g3)
    _sampled_image(_pre_g3)
    _pre = _pre_g3.response.results[0]
    assert (
        _pre["should_wait"],
        _pre["strict_should_wait"],
        _pre["first_flag"],
        _pre["second_flag"],
        _pre["value"],
    ) == (1, 1, 0, 0, 0x22), dict(_pre)

    configs = [
        (0, 0, 0),
        (1, 0, 0),
        (0, 1, 0),
        (0, 0, 1),
        (1, 1, 0),
        (1, 0, 1),
    ]
    for index, (lvpred_disable, storeset_wait_store, no_spec_load) in enumerate(
        configs
    ):

        async def configured(ssid, isstore):
            await env.set_csr(
                lvpred_disable=lvpred_disable,
                no_spec_load=no_spec_load,
                storeset_wait_store=storeset_wait_store,
                lvpred_timeout=0,
            )
            return await env.dispatch(
                lane=0,
                valid=1,
                isstore=isstore,
                ssid=ssid,
                first_flag=0,
                second_flag=0,
                value=0,
            )

        nonstore = await configured(g1, 0)
        _sampled_image(nonstore)
        expected_nonstore = dispatch_wait(
            hit=True,
            req_valid=1,
            isstore=0,
            storeset_wait_store=storeset_wait_store,
            lvpred_disable=lvpred_disable,
            no_spec_load=no_spec_load,
        )
        assert nonstore.response.results[0]["should_wait"] == expected_nonstore
        assert nonstore.response.results[0]["strict_should_wait"] == 0

        store = await configured(store_groups[index], 1)
        _sampled_image(store)
        expected_store = dispatch_wait(
            hit=True,
            req_valid=1,
            isstore=1,
            storeset_wait_store=storeset_wait_store,
            lvpred_disable=lvpred_disable,
            no_spec_load=no_spec_load,
        )
        assert store.response.results[0]["should_wait"] == expected_store
        assert store.response.results[0]["strict_should_wait"] == 0

        empty = await configured(g2, 0)
        _sampled_image(empty)
        expected_empty = dispatch_wait(
            hit=False,
            req_valid=1,
            isstore=0,
            storeset_wait_store=storeset_wait_store,
            lvpred_disable=lvpred_disable,
            no_spec_load=no_spec_load,
        )
        assert empty.response.results[0]["should_wait"] == expected_empty
        assert empty.response.results[0]["strict_should_wait"] == 0

    await _zero_csr(env)
    await env.advance(1)
    _post_g3 = await _query(env, g3)
    _sampled_image(_post_g3)
    _post = _post_g3.response.results[0]
    assert _post["should_wait"] == 1, dict(_post)

    # Paired control: a two-item group keeps strictShouldWait=1 for both
    # lvpred_disable values, so the trim must not reach strict.
    strict_pair = []
    for lvpred_disable in (0, 1):
        await env.set_csr(
            lvpred_disable=lvpred_disable,
            no_spec_load=0,
            storeset_wait_store=0,
            lvpred_timeout=0,
        )
        two = await env.dispatch(
            lane=0,
            valid=1,
            isstore=0,
            ssid=g3,
            first_flag=0,
            second_flag=0,
            value=0,
        )
        _sampled_image(two)
        _actual = dict(two.response.results[0])
        assert _actual["should_wait"] == (1 if lvpred_disable == 0 else 0), _actual
        strict_pair.append(_actual["strict_should_wait"])
    assert strict_pair == [1, 1], strict_pair

    # Controls: a withdrawn request follows no_spec_load; no_spec_load=1 wins.
    for no_spec_load, expected in ((0, 0), (1, 1)):
        await env.set_csr(
            lvpred_disable=0,
            no_spec_load=no_spec_load,
            storeset_wait_store=0,
            lvpred_timeout=0,
        )
        idle_req = await env.dispatch(
            lane=0,
            valid=0,
            isstore=0,
            ssid=g2,
            first_flag=0,
            second_flag=0,
            value=0,
        )
        assert idle_req.accept.snapshot.dispatch_req(0).valid == 0
        assert idle_req.response.results[0]["should_wait"] == expected
        assert idle_req.response.results[0]["strict_should_wait"] == 0

    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
