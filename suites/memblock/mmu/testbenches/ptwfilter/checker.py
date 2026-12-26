"""FIL-02/FIL-05 checks from the existing single-request completion case."""


def check_single_response(resp: dict, vpn: int, ppn: int) -> None:
    assert resp["valid"] == 1
    assert resp["s2xlate"] == 0
    assert resp["s1_entry_tag"] == ((vpn >> 3) & ((1 << 35) - 1))
    assert resp["s1_entry_ppn"] == ppn
    assert resp["valididx"] == [1] * 8
    assert resp["ppn_low"] == list(range(8))


def check_returned_fields(resp: dict, offered: dict) -> None:
    assert resp["prefetch"] == 0, "ITLB response unexpectedly marked as prefetch"
    for name, value in resp.items():
        if name in ("valid", "prefetch", "getgpa"):
            continue
        if name in ("valididx", "pteidx", "ppn_low"):
            expected = [offered.get(f"s1_{name}_{index}", 0) for index in range(8)]
        else:
            expected = offered.get(name, 0)
        assert value == expected, f"{name}: returned {value}, expected {expected}"
