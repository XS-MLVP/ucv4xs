"""Independent response comparison for TlbStorageWrapper_3.

The comparator receives expected values from the specification/oracle side and
compares them with immutable per-cycle port snapshots.  Hit is always compared;
payload fields are compared only when expected and on expected-hit cycles, so
miss-cycle payload residue is never consumed as valid data.  Output widths are
compared separately from visible-bit payload checks so a trimmed output keeps
its width failure while still checking the readable bits, and a restored wider
output is compared automatically.

Each accepted request cycle is compared under one exact verification-matrix id.
The collected field map carries the port and field name so a mismatch still
reports the first differing field path while ``ut_check`` receives the
declared matrix id without extra suffixes.
"""

from __future__ import annotations

from toffee import Scoreboard

from .transactions import ExpectedPort, G_PERM_0_FIELDS, PERM_0_FIELDS


def make_check(ut_check=None):
    """Build a (label, expected, actual) checker using ut_check or Scoreboard."""
    if ut_check is not None:

        def check(label, *, expected, actual):
            return ut_check(label, expected=expected, actual=actual)

        return check

    def check(label, *, expected, actual):
        return Scoreboard(label).check(expected=expected, actual=actual)

    return check


def matrix_label(label_prefix):
    """Normalize a matrix prefix to the exact declared behavior-matrix id."""
    label = str(label_prefix or "").strip()
    while label.endswith("."):
        label = label[:-1]
    if not label:
        raise ValueError("matrix comparison requires a non-empty matrix id")
    return label


def _add_width(expected, actual, key, spec_width, port_response, field_name):
    if field_name not in port_response.field_widths:
        raise ValueError(f"response is missing sampled width for field {field_name}")
    expected[key] = int(spec_width)
    actual[key] = int(port_response.field_widths[field_name])


def port_comparisons(port, expected, actual):
    """Build flat expected/actual comparison maps for one port response."""
    if port not in (0, 1, 2):
        raise ValueError(f"response port must be 0, 1 or 2, got {port!r}")
    if not isinstance(expected, ExpectedPort):
        raise TypeError(f"expected must be ExpectedPort, got {type(expected)!r}")
    prefix = f"P{port}"
    exp = {}
    act = {}
    checked = []

    _add_width(exp, act, f"{prefix}.hit_width", 1, actual, "hit")
    exp[f"{prefix}.hit"] = int(expected.hit)
    act[f"{prefix}.hit"] = int(actual.hit)
    checked.append("hit")
    if not expected.hit:
        return exp, act, checked

    if expected.ppn_0 is not None:
        exp[f"{prefix}.ppn_width"] = 36
        act[f"{prefix}.ppn_width"] = int(actual.ppn_width)
        checked.append("ppn_width")
        visible_mask = (1 << int(actual.ppn_width)) - 1
        exp[f"{prefix}.ppn_0"] = int(expected.ppn_0) & visible_mask
        act[f"{prefix}.ppn_0"] = int(actual.ppn_0)
        checked.append("ppn_0")
    if expected.pbmt_0 is not None:
        _add_width(exp, act, f"{prefix}.pbmt_0_width", 2, actual, "pbmt_0")
        exp[f"{prefix}.pbmt_0"] = int(expected.pbmt_0)
        act[f"{prefix}.pbmt_0"] = int(actual.pbmt_0)
        checked.append("pbmt_0")
    if expected.g_pbmt_0 is not None:
        _add_width(exp, act, f"{prefix}.g_pbmt_0_width", 2, actual, "g_pbmt_0")
        exp[f"{prefix}.g_pbmt_0"] = int(expected.g_pbmt_0)
        act[f"{prefix}.g_pbmt_0"] = int(actual.g_pbmt_0)
        checked.append("g_pbmt_0")
    if expected.perm_0 is not None:
        for name in PERM_0_FIELDS:
            if name in expected.perm_0:
                _add_width(
                    exp,
                    act,
                    f"{prefix}.perm_0_{name}_width",
                    1,
                    actual,
                    f"perm_0_{name}",
                )
                exp[f"{prefix}.perm_0_{name}"] = int(expected.perm_0[name])
                act[f"{prefix}.perm_0_{name}"] = int(actual.perm_0[name])
                checked.append(f"perm_0_{name}")
    if expected.g_perm_0 is not None:
        for name in G_PERM_0_FIELDS:
            if name in expected.g_perm_0:
                _add_width(
                    exp,
                    act,
                    f"{prefix}.g_perm_0_{name}_width",
                    1,
                    actual,
                    f"g_perm_0_{name}",
                )
                exp[f"{prefix}.g_perm_0_{name}"] = int(expected.g_perm_0[name])
                act[f"{prefix}.g_perm_0_{name}"] = int(actual.g_perm_0[name])
                checked.append(f"g_perm_0_{name}")
    return exp, act, checked


def compare_cycle(expected_ports, actual_cycle, check, *, expected_multi_hit=None,
                  label_prefix=""):
    """Compare all expected ports from one per-cycle snapshot under one matrix id."""
    if isinstance(expected_ports, dict):
        port_items = []
        for port, expected in sorted(expected_ports.items()):
            if port not in (0, 1, 2):
                raise ValueError(
                    f"expected port must be 0, 1 or 2, got {port!r}"
                )
            if not isinstance(expected, ExpectedPort):
                raise TypeError(
                    f"expected for port {port} must be ExpectedPort, "
                    f"got {type(expected)!r}"
                )
            port_items.append((port, expected))
    elif isinstance(expected_ports, (list, tuple)):
        if len(expected_ports) > 3:
            raise ValueError(
                f"expected port list has {len(expected_ports)} entries; at most 3 allowed"
            )
        port_items = []
        for port, expected in enumerate(expected_ports):
            if expected is None:
                continue
            if not isinstance(expected, ExpectedPort):
                raise TypeError(
                    f"expected for port {port} must be ExpectedPort, "
                    f"got {type(expected)!r}"
                )
            port_items.append((port, expected))
    else:
        raise TypeError(
            "expected_ports must be a dict or a list/tuple of ExpectedPort, "
            f"got {type(expected_ports)!r}"
        )
    if expected_multi_hit is not None:
        if type(expected_multi_hit) is not int or expected_multi_hit not in (0, 1):
            raise ValueError(
                f"expected_multi_hit must be 0 or 1, got {expected_multi_hit!r}"
            )

    expected_map = {}
    actual_map = {}
    checked = {}
    for port, expected in port_items:
        exp, act, fields = port_comparisons(
            port,
            expected,
            actual_cycle.ports[port],
        )
        expected_map.update(exp)
        actual_map.update(act)
        checked[port] = fields
    if expected_multi_hit is not None:
        expected_map["multiHit"] = int(expected_multi_hit)
        actual_map["multiHit"] = int(actual_cycle.multi_hit)
        checked["multiHit"] = ["multiHit"]
    if expected_map:
        check(
            matrix_label(label_prefix),
            expected=expected_map,
            actual=actual_map,
        )
    return checked


def compare_ports_port_response(port, expected, actual, check, *, label_prefix=""):
    """Compatibility helper comparing a single port under a matrix id."""
    exp, act, fields = port_comparisons(port, expected, actual)
    check(matrix_label(label_prefix), expected=exp, actual=act)
    return fields
