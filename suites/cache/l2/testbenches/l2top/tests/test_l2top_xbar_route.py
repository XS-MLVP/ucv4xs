"""Route, transform and response checks for TLXbar_5 inside L2Top."""

import pytest

from ..env.fabric import _XbarPeer

from suites.cache.l2.testbenches.l2top.env.mmio_bridge import OrderedMmioOverlapDriver


def _compare_all(ut_check, checks):
    failures = []
    for matrix_id, expected, actual in checks:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except Exception as exc:
            failures.append(exc)
    if failures:
        raise failures[0]


def _expected_route(address):
    if address >> 30 == 0 and ((address >> 12) & 0x3FFFF) == 0x38010:
        return 0
    # Current L2Top contract: out1 is a 128-byte aperture.
    if 0x38022080 <= address < 0x38022100:
        return 1
    return 2


def _xbar_requests():
    addresses = (
        0x38010000, 0x38010FF8,
        0x38022000, 0x38022078, 0x38022080, 0x380220F8, 0x38022100,
        0x00000000, 0x80000000, 0x400000000000,
    )
    requests = []
    for ingress in (0, 1):
        for index, address in enumerate(addresses):
            requests.append(dict(
                ingress=ingress,
                source=(0 if ingress == 0 else (index + 3) & 0xF),
                address=address,
                route=_expected_route(address),
            ))
    return tuple(requests)


@pytest.mark.scenario("S-XBAR-ROUTE")
def test_xbar_route(l2top_native_dut, ut_check):
    requests = _xbar_requests()
    peer = _XbarPeer(l2top_native_dut, requests).run()
    expected_routes = {0: [], 1: [], 2: []}
    expected_source = []
    expected_address = []
    for index, request in enumerate(requests):
        source = request["source"]
        ingress = request["ingress"]
        route = request["route"]
        expected_source.append((
            ingress,
            source if ingress == 1 else 0,
            0x10 if ingress == 0 else source,
        ))
        routed_address = request["address"] if route == 2 else request["address"] & ((1 << 30) - 1)
        expected_address.append((route, routed_address))
        expected_routes[route].append((
            ingress,
            0x10 if ingress == 0 else source,
            routed_address,
        ))
    actual_source = []
    actual_address = []
    for index, request in enumerate(requests):
        in_capture = peer.in_capture.get(index)
        out_capture = peer.out_capture.get(index)
        actual_source.append((
            in_capture[0] if in_capture else None,
            in_capture[1] if in_capture else None,
            out_capture[1] if out_capture else None,
        ))
        actual_address.append((
            out_capture[0] if out_capture else None,
            out_capture[2] if out_capture else None,
        ))
    expected_responses = (
        tuple(0 for request in requests if request["ingress"] == 0),
        tuple(request["source"] for request in requests if request["ingress"] == 1),
    )
    actual_responses = (
        tuple(source for source, _ in peer.responses[0]),
        tuple(source for source, _ in peer.responses[1]),
    )
    _compare_all(ut_check, (
        ("M-XBAR-OUT0", tuple(expected_routes[0]), tuple(peer.route_records[0])),
        ("M-XBAR-OUT1", tuple(expected_routes[1]), tuple(peer.route_records[1])),
        ("M-XBAR-OUT2", tuple(expected_routes[2]), tuple(peer.route_records[2])),
        ("M-XBAR-SRC", tuple(expected_source), tuple(actual_source)),
        ("M-XBAR-ADDR", tuple(expected_address), tuple(actual_address)),
        ("M-XBAR-ADDR", expected_responses, actual_responses),
        ("M-XBAR-OUT2", True, peer.backpressured),
    ))
