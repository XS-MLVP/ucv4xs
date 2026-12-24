"""Feed the accepted functional coverage groups from the monitor snapshot.

The groups in :mod:`coverage` were defined in the coverage stages.  They are
sampled here from the same immutable cycle snapshot that the checker uses, so
coverage never consumes a separate event stream and never changes an expected
value.  Every call supplies all points of a group because Toffee requires the
full field set for a manual transaction sample; missing points would be an
accounting error, not an empty observation.
"""

from __future__ import annotations

from typing import Mapping, Optional, Tuple

from suites.backend.fp_region.testbenches.fp_reg_file.coverage import DATA_ALL_ONES, FUNCTIONAL_GROUPS, data_class

def coverage_groups(capture: bool = True) -> Mapping[str, object]:
    """Build one fresh set of functional groups for a single environment.

    ``capture=True`` registers each formal group with the active runner coverage
    sink so the official functional-coverage report reflects its sampled bins;
    the environment still drives every bin through explicit transaction
    sampling from the one monitor snapshot (these groups are never added to an
    ``Execution(coverage=...)`` list, which would forbid manual sampling).
    ``capture=False`` builds a local, unregistered set for infrastructure
    self-checks so paused selftest sampling cannot pollute the formal report.
    """
    return {
        name: definition.instantiate("%s.ut" % definition.name, capture=capture)
        for name, definition in FUNCTIONAL_GROUPS.items()
    }


def _address_class(addr: int) -> str:
    if addr == 0:
        return "addr_0"
    if addr == 255:
        return "addr_255"
    return "addr_mid"


def _boundary(addr: int) -> int:
    return addr if addr in (0, 255, 128) else -1


def _memory_class(addr: int) -> str:
    if addr < 86:
        return "low"
    if addr >= 171:
        return "high"
    return "middle"


def _index_class(addr: int):
    if addr == 0:
        return 0
    if addr == 255:
        return 255
    return "index_random"


def _merge_pattern(datas: Tuple[int, ...], merged: int) -> str:
    if len(datas) == 2 and (datas[0] ^ datas[1]) & DATA_ALL_ONES == DATA_ALL_ONES:
        return "complementary"
    return data_class(merged)


class CycleCoverage:
    """Record one checked cycle into the functional groups."""

    def __init__(self, capture: bool = True):
        self.capture = capture
        self.groups = coverage_groups(capture=capture)

    def record_rejected_input(self) -> None:
        """Record an out-of-range producer offer rejected before any edge.

        The transaction API validates address/port/data domains before driving
        pins, so this event has no DUT sampling edge; it is observed together
        with the rejection assertion in the functional test.
        """
        self.groups["input"].sample(
            {"input_legal_domain": "addr_out_of_range"}
        )

    def record(
        self,
        observation,
        oracle,
        last_read: Optional[Tuple[int, ...]],
        ages: Mapping[int, int],
    ) -> None:
        reads = observation.read_addrs
        active = observation.active_writes
        post = observation.post_read_data
        groups = self.groups

        focus = reads[0] if reads else (active[0].addr if active else 0)
        groups["port"].sample(
            {
                "port_parallel": (
                    "full"
                    if len(active) == 7 and len(set(reads)) == 14
                    else ("partial" if active else "none")
                ),
                "port_scope": "no_control_ports",
                "address_boundary": _boundary(focus),
                "mem_index_class": _memory_class(focus),
            }
        )
        groups["input"].sample(
            {
                "input_legal_domain": (
                    "addr_in_range" if active else "wen_zero_no_write"
                ),
            }
        )

        written = {item.addr for item in active}
        for port, addr in enumerate(reads):
            latch = (
                "address_held"
                if last_read is not None and last_read[port] == addr
                else "address_changed"
            )
            if active:
                follow = (
                    "same_addr_write_follows"
                    if addr in written
                    else "offaddr_write_keeps"
                )
            else:
                follow = "stable_no_write"
            groups["read"].sample(
                {
                    "read_port": port,
                    "read_addr_class": _address_class(addr),
                    "read_data_class": data_class(post[port]),
                    "read_latch_change": latch,
                    "read_follow": follow,
                }
            )
            if oracle.is_known(addr) and addr not in written:
                writer = oracle.last_writer(addr)
                groups["write"].sample(
                    {
                        "write_port": 0 if writer is None else writer,
                        "write_data_class": data_class(int(oracle.value(addr))),
                        "write_addr_class": _address_class(addr),
                        "write_accept": "wen_zero_noop",
                        "persist_cycles": min(int(ages.get(addr, 0)), 3),
                    }
                )

        for item in active:
            groups["write"].sample(
                {
                    "write_port": item.port,
                    "write_data_class": data_class(item.data),
                    "write_addr_class": _address_class(item.addr),
                    "write_accept": "wen_one_commit",
                    "persist_cycles": 0,
                }
            )

        if active:
            written = {item.addr for item in active}
            untouched_known = [
                addr for addr in oracle.known_addresses() if addr not in written
            ]
            if untouched_known:
                keep = active[0]
                groups["write"].sample(
                    {
                        "write_port": keep.port,
                        "write_data_class": data_class(keep.data),
                        "write_addr_class": _address_class(keep.addr),
                        "write_accept": "write_a_keeps_b",
                        "persist_cycles": 0,
                    }
                )

        grouped: dict[int, list] = {}
        for item in active:
            grouped.setdefault(item.addr, []).append(item)
        for requests in grouped.values():
            width = len(requests)
            merged = 0
            for item in requests:
                merged |= item.data
            has_zero = any(item.data == 0 for item in requests)
            if width == 1:
                if not has_zero:
                    continue
                groups["merge"].sample(
                    {"merge_width": 1, "merge_data_pattern": data_class(merged)}
                )
                groups["merge_zero"].sample(
                    {"merge_zero": "single_port_zero_clears"}
                )
                continue
            if width not in (2, 3, 7):
                continue
            groups["merge"].sample(
                {
                    "merge_width": width,
                    "merge_data_pattern": _merge_pattern(
                        tuple(item.data for item in requests), merged
                    ),
                }
            )
            if has_zero and merged != 0:
                groups["merge_zero"].sample(
                    {"merge_zero": "multi_port_zero_keeps_ones"}
                )

        if active:
            relations = set()
            for item in active:
                if item.addr in reads:
                    relations.add("same_addr_this_cycle")
                elif last_read is not None and item.addr in last_read:
                    relations.add("prelatched_same_addr")
                else:
                    relations.add("offaddr")
            for relation in relations:
                groups["rw"].sample(
                    {"rw_relation": relation, "rw_phase": "post_edge_new"}
                )
                if relation != "offaddr":
                    groups["rw"].sample(
                        {"rw_relation": relation, "rw_phase": "pre_edge_old"}
                    )
            for item in active:
                groups["debug"].sample(
                    {
                        "debug_index_class": _index_class(item.addr),
                        "debug_visibility": "same_step_after_write",
                    }
                )
        else:
            known = next((addr for addr in reads if oracle.is_known(addr)), None)
            if known is not None:
                groups["debug"].sample(
                    {
                        "debug_index_class": _index_class(known),
                        "debug_visibility": "unchanged_without_write",
                    }
                )

        for addr in observation.newly_initialized:
            groups["init"].sample(
                {
                    "init_prewrite": "prewrite_unknown_not_compared",
                    "init_first_write": "first_write_determined",
                }
            )
