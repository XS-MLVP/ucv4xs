"""Projection and comparison helpers for VecExcpDataMergeModule results."""

from __future__ import annotations

from typing import Iterable, Sequence

from .transactions import ReadChannel, TransactionResult, WriteChannel


def read_batches_key(batches: Sequence[Sequence[ReadChannel]]):
    key = []
    for batch in batches:
        row = []
        for ch in batch:
            if ch.valid:
                row.append((ch.lane, ch.source, 1, ch.addr, ch.is_v0))
            else:
                row.append((ch.lane, ch.source, 0))
        key.append(tuple(row))
    return tuple(key)


def write_batches_key(batches: Sequence[Sequence[WriteChannel]]):
    key = []
    for batch in batches:
        row = []
        for ch in batch:
            if ch.valid:
                row.append((ch.lane, 1, ch.addr, ch.data, ch.is_v0))
            else:
                row.append((ch.lane, 0))
        key.append(tuple(row))
    return tuple(key)


def write_addresses_key(batches: Sequence[Sequence[WriteChannel]]):
    key = []
    for batch in batches:
        row = []
        for ch in batch:
            if ch.valid:
                row.append((ch.lane, 1, ch.addr, ch.is_v0))
            else:
                row.append((ch.lane, 0))
        key.append(tuple(row))
    return tuple(key)


def check_reset(ut_check, quiet: bool, matrix_id: str = "M-RESET") -> None:
    ut_check(matrix_id, expected={"quiet": True}, actual={"quiet": bool(quiet)})


def check_transaction(ut_check, result: TransactionResult, matrix_id: str) -> None:
    """Compare the projection named by matrix_id using the shared ut_check."""
    exp = result.expected
    obs = result.observed
    expected_reads = read_batches_key(exp.read_batches)
    actual_reads = read_batches_key(obs.read_batches)
    expected_writes = write_batches_key(exp.write_batches)
    actual_writes = write_batches_key(obs.write_batches)
    expected_write_addrs = write_addresses_key(exp.write_batches)
    actual_write_addrs = write_addresses_key(obs.write_batches)

    if matrix_id.startswith("M-MAP") or matrix_id == "M-REMAP-INDEX":
        expected = {"reads": expected_reads, "write_addrs": expected_write_addrs}
        actual = {"reads": actual_reads, "write_addrs": actual_write_addrs}
    elif matrix_id in {"M-ARCH-ELEMENT", "M-ARCH-REGISTER", "M-BYTE-EEW", "M-WRITE-ONCE"}:
        expected = {"writes": expected_writes}
        actual = {"writes": actual_writes}
    elif matrix_id == "M-READ-ADDR":
        expected = {"reads": expected_reads}
        actual = {"reads": actual_reads}
    elif matrix_id == "M-BUSY":
        expected = {"accepted": True, "saw_busy": True, "completed": True}
        actual = {
            "accepted": obs.accepted,
            "saw_busy": obs.saw_busy,
            "completed": obs.completed,
        }
    elif matrix_id == "M-TRIGGER":
        expected = {
            "accepted": True,
            "reads": expected_reads,
            "writes": expected_writes,
        }
        actual = {
            "accepted": obs.accepted,
            "reads": actual_reads,
            "writes": actual_writes,
        }
    elif matrix_id == "M-NO-SPURIOUS":
        expected = {
            "idle_before": True,
            "idle_after": True,
            "reads": expected_reads,
            "writes": expected_writes,
        }
        actual = {
            "idle_before": obs.idle_before_quiet,
            "idle_after": obs.idle_after_quiet,
            "reads": actual_reads,
            "writes": actual_writes,
        }
    else:
        expected = {"reads": expected_reads, "writes": expected_writes}
        actual = {"reads": actual_reads, "writes": actual_writes}

    ut_check(matrix_id, expected=expected, actual=actual)
