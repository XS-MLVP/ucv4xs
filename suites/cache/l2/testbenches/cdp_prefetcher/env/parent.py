"""Single clock owner for unmodified L2Top pre-edge input captures."""

from ..transactions import L2Request


def replay_parent(dut, capture, checker):
    """Drive all sparse changes, settle and sample both interfaces before each edge."""
    ports = dut.GetXPort()
    inputs = {k: ports.Get(k) for k in ports.GetKeys() if k != "clock" and ports.Get(k).IsInIO()}
    changes = capture["changes"]
    assert capture["edges"] == 3418 and changes["0"]["reset"] == 1
    assert len(inputs) == 115 and inputs.keys() == changes["0"].keys()
    prefix = "CdpPrefetcherDut_top.CDPPrefetcher.sendUnit.tlbArb.lowArb."
    arb = tuple(dut.GetInternalSignal(prefix + k)
                for k in ("valids", "chosenOH", "pendingMask", "rrSelOH",
                          "io_out_ready", "io_out_bits_vaddr"))
    assert all(pin is not None for pin in arb)

    for edge in range(capture["edges"]):
        for field, value in changes.get(str(edge), {}).items():
            inputs[field].ImmSet(value)
        dut.RefreshComb()
        if not dut.reset.value:
            request = None
            if dut.io_tlbReq_req_valid.value:
                request = (int(dut.io_tlbReq_req_bits_vaddr.value),
                           int(dut.io_tlbReq_req_bits_isPrefetch.value))
            response = None
            if dut.io_tlbReq_resp_valid.value:
                response = (bool(dut.io_tlbReq_resp_bits_miss.value),
                            int(dut.io_tlbReq_resp_bits_paddr_0.value))
            offer = None
            if dut.io_pftReq_valid.value:
                offer = L2Request(
                    tag=int(dut.io_pftReq_bits_tag.value), set=int(dut.io_pftReq_bits_set.value),
                    vaddr=int(dut.io_pftReq_bits_vaddr.value), need_t=bool(dut.io_pftReq_bits_needT.value),
                    source=int(dut.io_pftReq_bits_source.value), pf_source=int(dut.io_pftReq_bits_pfSource.value),
                    depth=int(dut.io_pftReq_bits_cdpPfDepth.value),
                )
            checker.observe(edge, request, bool(dut.io_tlbReq_req_ready.value), response,
                            offer, bool(dut.io_pftReq_ready.value), tuple(int(pin.value) for pin in arb))
        dut.Step(1)
    checker.finish()
