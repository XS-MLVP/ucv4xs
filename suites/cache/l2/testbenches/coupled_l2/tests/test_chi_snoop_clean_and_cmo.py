"""Controlled clean-down and nested writeback CHI protocol histories."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import (
    check_clean_shared_invalidate,
    check_cmo_rxsnp_metadata,
    check_cmo_snoop_overlap,
    check_copyback_tl,
    check_nested_snoop_task,
    check_read_chi,
)
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.model import CacheLineExpectation, GetExpectation


CLEAN_VECTORS = {
    "clean0": (1229, "376d46a9e2cc6592c3a15ea3b02bb4464e7ca394d5198e6ebcafb3faaf141fa9",
               "27218350504a5f6a67b8783cf6adc8cfdfd9329064a1e72a2c486e3166b4de1f"),
    "clean1": (1291, "aab4a886f32c2767899fa390c5ad695a66ec2d7ed052f2175c3c625cc0158d19",
               "adfa919fc9403521ae2450950f519acc3c0ea4c6d45fa2237ee53fa35a5a1ddd"),
    "dirty0": (1231, "c315d829e728e9d9c184e02802036a816945cba3769bb8cae659c4c631db04b3",
               "d635aaf75aca7b0e1a752584ac426ffcf43ef94351bfdab7ba23a2a692f24216"),
    "dirty1": (1293, "e5b3372d36c7c38ae276b36283bfcba1bd3e03603a96d8f2901f82c2abf22631",
               "4ddba179d03d1d561d1334d357f2f5b48c0730cc24373772a05991bf9f2be119"),
}

NEST_VECTORS = {
    "same": ("1701eaf811fb9899511b7bd8e4d439cbe36405a4d7ec89b5adf255aac3b56b25",
             "2c3744a00685d6bb369a46de366ebf6fe8b0257566291e0eb08dde0a1aff1bc7"),
    "diff": ("2094de4cb7a2ed70c8543f2628b7ee88d68d9ef0d1012f31793fdf7a8b6b8893",
             "9119e13f7df0f7646cb3842836ab0ad725ae7a4258436257ffbfb8742b5e049c"),
}


CLEAN_CREDIT_VECTORS = {
    "dirty0": (
        "f5b5ed4aa0ca4a56a452054d95a56cc2b910f4956a8902d6530755544426f7d2",
        "365b5906e667b888e96e319aeec1ead44fd4dc47e03a4537d54dddb197aed22b",
        "c02e76dcc88f055f16979141818020413a5ce121efabf66e854d2d4f7de866cd",
    ),
    "dirty1": (
        "f0c746420ed404ae61b96061914a8ac7cb22cc3a64f1afa0ad704a4ecbc64ab3",
        "417f375afd24acbdb5bf66d72d356d27681f9aa6dd84d071bc62716d6bc02439",
        "d71d4d2b295761ad824a6a98b53e922b9ddebdd86725fddf5c10d7a1d1be766f",
    ),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", (*CLEAN_VECTORS, "dirty0_replenished", "dirty1_replenished"))
def test_clean_shared_then_invalidate(coupled_l2_native_dut, case, record_property):
    base = case.removesuffix("_replenished")
    replenish = base != case
    edges, vector, parent = CLEAN_VECTORS[base]
    if replenish:
        inner, outer, fst = CLEAN_CREDIT_VECTORS[base]
        replay = CacheReplay(
            coupled_l2_native_dut, "chi-clean-credit-return-20261222", edges,
            {"SHA256SUMS": "eca8c97487b7cdefcab8ad6c47ae6d418118ffb6cfefe2d0802b97b4fd43133a",
             f"{base}/inner.json": inner, f"{base}/outer.json": outer, f"{base}/cdp.fst": fst},
            check_links=True, allow_snoop=True, allow_probes=True,
        )
    else:
        replay = CacheReplay(
            coupled_l2_native_dut, "chi-clean-shared-invalidate-20261222", edges,
            {"SHA256SUMS": "9a1f7e37d56dbc2d05908343b778d6bcd37d89cc643669fa32793e57ef50ef30",
             f"{base}/inner.json": vector},
            projection_source=parent, check_links=True, allow_snoop=True, allow_probes=True,
        )
    chain, dirty = base.endswith("1"), base.startswith("dirty")
    dat_credit = []

    def observe_credit(edge):
        if 1130 <= edge <= 1134:
            dat_credit.append((edge, replay.value("io_lcreditCHI_tx_dat_flitv"),
                               replay.value("io_lcreditCHI_tx_dat_lcrdv"), replay.credits["tx_dat"]))

    replay.run((observe_credit,) if dirty else ())
    assert replay.reset_release == 9
    if dirty:
        # Compare prior consumption and next-edge returns against the fixed
        # four-credit HN budget. Credit returned on 1132 cannot fund that flit.
        assert replay.first_credit["tx_dat"] == 4
        assert dat_credit == [
            (1130, 0, 0, 4), (1131, 1, 0, 3),
            (1132, 1, int(replenish), 3 if replenish else 2),
            (1133, 0, int(replenish), 4 if replenish else 2),
            (1134, 0, 0, 4 if replenish else 2),
        ], ("TXDAT controlled credit history", dat_credit)
        record_property("checked_txdat_credit_history", dat_credit)
    replay.check_link_drain(retained_debits={"tx_dat": 2} if dirty and not replenish else None)
    line = GetExpectation(0x80200100, (int(dirty), 0), 64)
    check_clean_shared_invalidate(replay.tl, replay.chi, line, chain=chain, dirty=dirty)
    assert replay.edge_count - 1 - max(replay.tl[-1].edge, replay.chi[-1][0]) >= 16

    index = next(i for i, event in enumerate(replay.tl) if event.channel == "c")
    bad_tl = replay.tl.copy()
    event = bad_tl[index]
    bad_tl[index] = replace(event, fields={**event.fields, "param": event.fields["param"] ^ 1})
    with pytest.raises(AssertionError, match="clean-down C permission"):
        check_clean_shared_invalidate(bad_tl, replay.chi, line, chain=chain, dirty=dirty)
    index = next(i for i, row in enumerate(replay.chi) if row[1] == "rx_snp")
    bad_chi = replay.chi.copy()
    edge, channel, word = bad_chi[index]
    bad_chi[index] = (edge, channel, word ^ (1 << 101))
    with pytest.raises(AssertionError, match="SNP SrcID"):
        check_clean_shared_invalidate(replay.tl, bad_chi, line, chain=chain, dirty=dirty)
    replay.record(record_property)
    record_property("checked_clean_shared_then_invalidate", (chain, dirty))


CLEAN_NEST_VECTORS = {
    "same": ("dd5b5d39879772c5868f32a525972f9e403366471faa6a5ec6eaf6fc5a9bb557",
             "a876069f5edfc563551b093ec5f1ac8dca4215880b84c1b203698abbfb3e1c13",
             "cbad26f699bae1a88683f57b9a7dd3160b96d84ad602d8eb7020d350f3b0417c"),
    "diff": ("e8071370a7b0517292c0add1886b285b00f67075f36d292690c6338f186b6d3c",
             "056108c521155d114db2cb35a7505c0334fb0bf620aa85796d4aa815136d8be2",
             "5b2de1b904ab7ab0f60bd01db19db179051ac1be819279150ebc9d8774c052f4"),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", (
    *NEST_VECTORS, "clean_same", "clean_diff",
    pytest.param("clean_same_dataerr", marks=pytest.mark.uncertain(
        reason="Local ReleaseData and RXSNP metadata are checked. Error response and recovery "
               "for the production HN require an independent endpoint contract.",
        reference="operator_inputs/rxsnp-dataerr-parent-20261224/review.md",
    )),
    pytest.param("clean_diff_dataerr", marks=pytest.mark.uncertain(
        reason="The unrelated snoop and local CBO obligations are checked. Production HN "
               "handling and recovery of the corrupt CopyBack remain open.",
        reference="operator_inputs/rxsnp-dataerr-parent-20261224/review.md",
    )),
))
def test_cmo_snoop_nesting(coupled_l2_native_dut, case, record_property):
    clean_only = case.startswith("clean_")
    data_error = case.endswith("_dataerr")
    address_case = case.removeprefix("clean_").removesuffix("_dataerr")
    if clean_only:
        vector, parent, outer = CLEAN_NEST_VECTORS[address_case]
        replay = CacheReplay(
            coupled_l2_native_dut, "chi-cmo-writeclean-nest-20261222", 1209,
            {"SHA256SUMS": "7101b570779a4220e45cab9479bea61959f423d48727d70829b873e61eefebbd",
             f"{address_case}/inner.json": vector, f"{address_case}/cdp.fst": parent,
             f"{address_case}/outer.json": outer},
            check_links=True, allow_snoop=True,
        )
    else:
        vector, parent = NEST_VECTORS[address_case]
        replay = CacheReplay(
            coupled_l2_native_dut, "chi-cmo-snp-nest-20261222", 1209,
            {"SHA256SUMS": "448d2974a6f3e24096a6db8f1f5daff2946f8ebc60cf4dc4de6d13fb8044b01f",
             f"{address_case}/inner.json": vector},
            projection_source=parent, check_links=True, allow_snoop=True,
        )
    same = address_case == "same"
    line = CacheLineExpectation(0x80200000, 0x80200000, True)
    prefix = "slices_0.rxsnp."
    valid, = replay.internal((prefix + "io_task_valid",))
    pins = replay.internal(tuple(prefix + name for name in (
        "io_task_ready", "io_task_bits_set", "io_task_bits_tag", "io_task_bits_txnID",
        "io_task_bits_chiOpcode", "io_task_bits_snpHitRelease",
        "io_task_bits_snpHitReleaseToInval", "io_task_bits_snpHitReleaseToClean",
        "io_task_bits_snpHitReleaseWithData", "io_task_bits_snpHitReleaseIdx",
    )))
    mshr = "slices_0.mshrCtl."
    meta = replay.internal(tuple(mshr + name for name in (
        "io_msInfo_0_valid", "io_msInfo_0_bits_meta_state",
        "io_msInfo_0_bits_meta_dirty", "io_nestedwb_b_inv_dirty",
    ) + (("io_nestedwb_b_toN", "io_nestedwb_b_toClean") if clean_only else ())))
    tasks, states = [], []
    check_metadata = clean_only
    directory, slot_meta, accepted = [], [], []
    if check_metadata:
        meta_fields = ("dirty", "state", "clients", "alias", "prefetch", "prefetchSrc",
                       "accessed", "tagErr", "dataErr", "cdpPfDepth")
        dir_prefix = "slices_0.directory."
        dir_valid, = replay.internal((dir_prefix + "io_resp_valid",))
        dir_pins = replay.internal(tuple(dir_prefix + "io_resp_bits_" + field for field in (
            "hit", "tag", "set", "replacerInfo_channel", "replacerInfo_opcode",
            *(f"meta_{field}" for field in meta_fields),
        )))
        slot_pins = replay.internal(tuple(mshr + "io_msInfo_0_" + field for field in (
            "valid", *(f"bits_meta_{field}" for field in meta_fields),
        )))
        snoop_pins = replay.internal(tuple(prefix + field for field in (
            "replaceNestSnpMask",
            "io_task_bits_set", "io_task_bits_tag", "io_task_bits_txnID",
            "io_task_bits_chiOpcode", "io_task_bits_snpHitRelease", "io_task_bits_snpHitReleaseIdx",
            *(f"io_task_bits_snpHitReleaseMeta_{field}" for field in meta_fields),
        )))
    if data_error:
        # This derived input changes only C.corrupt on the two original
        # ReleaseData beats of an existing TtoN eviction.
        replay.changes[1086]["auto_in_0_c_bits_corrupt"] = 1
        replay.changes[1088]["auto_in_0_c_bits_corrupt"] = 0

    def observe(edge):
        if int(valid.value):
            task = replay.sample(pins)
            tasks.append((edge, *task))
            if check_metadata and task[0]:
                accepted.append((edge, *replay.sample(snoop_pins)))
        states.append((edge, replay.sample(meta)))
        if check_metadata:
            if int(dir_valid.value):
                directory.append((edge, replay.sample(dir_pins)))
            slot_meta.append((edge, replay.sample(slot_pins)))

    replay.run((observe,))
    replay.check_link_drain()
    assert replay.reset_release == 9
    if check_metadata:
        endpoints = check_cmo_rxsnp_metadata(directory, slot_meta, accepted, line,
                                             int(data_error), same=same)
        if same:
            wrong = [(*sample[:-2], sample[-2] ^ 1, sample[-1]) for sample in accepted]
            with pytest.raises(AssertionError, match="independent metadata handoff"):
                check_cmo_rxsnp_metadata(directory, slot_meta, wrong, line, int(data_error))
            record_property("checked_cmo_rxsnp_data_error", (endpoints, accepted))
        else:
            accept = endpoints[1]
            active = dict(slot_meta)[accept]
            wrong = [(edge, (*row[:-2], row[-2] ^ 1, row[-1])) if edge == accept else (edge, row)
                     for edge, row in slot_meta]
            with pytest.raises(AssertionError, match="live CBO slot metadata"):
                check_cmo_rxsnp_metadata(directory, wrong, accepted, line, int(data_error), same=False)
            assert slot_meta[-1][1][0] == 0, "dirty CMO slot still live after bounded completion"
            record_property("checked_cmo_unrelated_snoop", {
                "directory_and_handoff": endpoints, "slot_at_handoff": active,
                "snoop_mask_and_identity": accepted[0][:8],
            })
    if data_error and same:
        check_copyback_tl(replay.tl, line, 0, cbo_opcode=12, release_corrupt=1)
        check_read_chi(replay.chi[:4], line, 0, (0, 0), unique=True)
        releases = [event for event in replay.tl if event.channel == "d" and event.fields["opcode"] == 6]
        assert len(releases) == 1 and releases[0].edge < accepted[0][0]
        replies = [(edge, channel, hex(word)) for edge, channel, word in replay.chi
                   if channel in ("tx_rsp", "tx_dat") and (word >> 26) & 0xfff == 0x633]
        assert replies and all(edge > accepted[0][0] for edge, *_ in replies), (
            "RXSNP accepted snoop response identity and timing", replies)
        record_property("observed_rxsnp_error_response", replies)
        record_property("observed_corrupt_release_ack", releases[0].fields)
    else:
        check_cmo_snoop_overlap(replay.tl, replay.chi, line, same=same, clean_only=clean_only,
                                release_corrupt=int(data_error))
    check_nested_snoop_task(tasks, states, line, same=same, clean_only=clean_only)
    assert replay.edge_count - 1 - max(replay.tl[-1].edge, replay.chi[-1][0]) >= 16

    bad_tasks = [(*task[:6], task[6] ^ 1, *task[7:]) for task in tasks]
    with pytest.raises(AssertionError, match="nested snoop hit classification"):
        check_nested_snoop_task(bad_tasks, states, line, same=same, clean_only=clean_only)
    if clean_only and same:
        bad_states = [(edge, (*row[:3], 1, *row[4:])) if edge == 1103 else (edge, row)
                      for edge, row in states]
        with pytest.raises(AssertionError, match="nested Clean b_inv_dirty"):
            check_nested_snoop_task(tasks, bad_states, line, same=True, clean_only=True)
    if data_error:
        no_ack = [event for event in replay.tl if not (
            event.channel == "d" and event.fields["opcode"] == 6
        )]
        with pytest.raises(AssertionError, match="TL sequence"):
            check_copyback_tl(no_ack, line, 0, cbo_opcode=12, release_corrupt=1)
    else:
        index = next(i for i, row in enumerate(replay.chi) if row[1] == "tx_dat" and
                     (row[2] >> 49) & 15 == 2)
        bad_chi = replay.chi.copy()
        edge, channel, word = bad_chi[index]
        bad_chi[index] = (edge, channel, word ^ (1 << 98))
        with pytest.raises(AssertionError, match="nested invalid CopyBack|CopyBack byte enable"):
            check_cmo_snoop_overlap(replay.tl, bad_chi, line, same=same, clean_only=clean_only)

    replay.record(record_property)
    record_property("nested_cmo_task_edges", [task[0] for task in tasks if task[1]])
    nested_control = 5 if clean_only else 3
    record_property("nested_cmo_write_edges", [edge for edge, state in states if state[nested_control]])
