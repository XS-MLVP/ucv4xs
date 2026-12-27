"""Independent transaction-level oracle for VecExcpDataMergeModule.

The architectural partial-write rule comes from the provided Sail vector
load/store semantics.  Physical-slot selection and the four-lane batching are
explicitly inferred from the design contract and kept separate from the
architectural data rule.
"""

from __future__ import annotations

from typing import Mapping, Sequence

from .transactions import (
    ExceptionTxn,
    ExpectedTransaction,
    ReadChannel,
    RegMapEntry,
    WriteChannel,
)


def _no_less_than_m1(vlmul: int) -> int:
    return 0 if (vlmul & 0b100) else (vlmul & 0b11)


def _segment_locs(nf: int, dvemul: int) -> tuple[int, ...]:
    n_fields = nf + 1
    emul_regs = 1 << dvemul
    if n_fields == 2 and emul_regs == 2:
        return (0, 2, 1, 3, 0, 0, 0, 0)
    if n_fields == 2 and emul_regs == 4:
        return (0, 4, 1, 5, 2, 6, 3, 7)
    if n_fields == 3 and emul_regs == 2:
        return (0, 2, 4, 1, 3, 5, 0, 0)
    if n_fields == 4 and emul_regs == 2:
        return (0, 2, 4, 6, 1, 3, 5, 7)
    return tuple(range(8))


def _indexed_locs(ivemul: int, dvemul: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    old: list[int] = []
    new: list[int] = []
    for idx in range(8):
        if ivemul <= dvemul:
            old.append(idx)
            new.append(idx)
        elif ivemul == dvemul + 1:
            old.append((idx << 1) & 0x7)
            new.append(((idx << 1) | 1) & 0x7)
        elif ivemul == dvemul + 2:
            old.append((idx << 2) & 0x7)
            new.append(((idx << 2) | 3) & 0x7)
        else:
            old.append(0)
            new.append(7)
    return tuple(old), tuple(new)


def _merge_bytes(old_data: int, new_data: int, offset: int) -> int:
    if offset <= 0:
        return old_data & ((1 << 128) - 1)
    if offset >= 16:
        return new_data & ((1 << 128) - 1)
    mask = (1 << (offset * 8)) - 1
    return ((new_data & mask) | (old_data & ~mask)) & ((1 << 128) - 1)


def _range_for_vd(vd_idx: int, nf: int, deew_shift: int) -> tuple[int, int]:
    n_fields = nf + 1
    group = vd_idx // n_fields
    from_idx = (16 * group) >> deew_shift
    until_idx = (16 * (group + 1)) >> deew_shift
    return from_idx, until_idx


def _read_batch(entries: Sequence[ReadChannel | None]) -> tuple[ReadChannel, ...]:
    result = []
    for lane in range(8):
        if entries[lane] is None:
            source = "old" if lane < 4 else "new"
            result.append(ReadChannel(lane=lane, source=source, valid=False))
        else:
            result.append(entries[lane])
    return tuple(result)


def _write_batch(entries: Sequence[WriteChannel | None]) -> tuple[WriteChannel, ...]:
    result = []
    for lane in range(4):
        if entries[lane] is None:
            result.append(WriteChannel(lane=lane, valid=False))
        else:
            result.append(entries[lane])
    return tuple(result)


def build_expected(
    txn: ExceptionTxn,
    regmaps: Sequence[RegMapEntry],
    vprf: Mapping[int, int],
) -> ExpectedTransaction:
    """Build all expected read and write batches from the transaction inputs."""
    txn.validate()
    if len(regmaps) != 8:
        raise ValueError(f"regmaps must contain 8 entries, got {len(regmaps)}")

    vemul = (txn.vlmul + txn.veew - txn.vsew) & 0x7
    dvemul = txn.vlmul if txn.is_indexed else vemul
    ivemul = vemul
    dv_noless = _no_less_than_m1(dvemul)
    iv_noless = _no_less_than_m1(ivemul)
    non_seg_indexed = txn.is_indexed and txn.nf == 0
    deew_shift = txn.vsew if txn.is_indexed else txn.veew

    if txn.is_vlm:
        max_vd_idx = 1
    elif txn.is_whole:
        max_vd_idx = txn.nf + 1
    else:
        max_vd_idx = (txn.nf + 1) << dv_noless
    if max_vd_idx > 8:
        raise ValueError(
            f"illegal vector group size: nf={txn.nf}, dvemul={dvemul} -> {max_vd_idx}"
        )

    range_nf = 0 if txn.is_whole else txn.nf
    in_range = []
    for idx in range(8):
        lo, hi = _range_for_vd(idx, range_nf, deew_shift)
        in_range.append(txn.is_vlm or (lo <= txn.vstart < hi))
    use_new_until = next((idx for idx, hit in enumerate(in_range) if hit), 8)
    need_merge_until = use_new_until + (0 if txn.is_whole else txn.nf) + 1
    handle_until = max_vd_idx
    e8_offset = (txn.vstart << deew_shift) & 0xF

    if non_seg_indexed:
        old_locs, new_locs = _indexed_locs(ivemul, dvemul)
    elif txn.is_whole:
        old_locs = tuple(range(8))
        new_locs = tuple(range(8))
    else:
        table = _segment_locs(txn.nf, dv_noless)
        old_locs = table
        new_locs = table

    expected = ExpectedTransaction(
        use_new_until=use_new_until,
        need_merge_until=need_merge_until,
        handle_until=handle_until,
        e8_offset=e8_offset,
        deew_shift=deew_shift,
        max_vd_idx=max_vd_idx,
        dvemul=dvemul,
        ivemul=ivemul,
        non_seg_indexed=non_seg_indexed,
    )

    current = use_new_until
    while current < handle_until:
        merge_phase = current < need_merge_until
        lanes = [
            lane
            for lane in range(4)
            if current + lane < handle_until
            and (not merge_phase or current + lane < need_merge_until)
        ]
        if not lanes:
            break

        read_entries: list[ReadChannel | None] = [None] * 8
        write_entries: list[WriteChannel | None] = [None] * 4

        for lane in lanes:
            idx = current + lane
            old_loc = old_locs[idx]
            new_loc = new_locs[idx]
            old_map = regmaps[old_loc]
            new_map = regmaps[new_loc]
            old_data = vprf[old_map.old_preg]
            new_data = vprf[new_map.new_preg]
            old_is_v0 = (old_map.lreg == 0) and (lane == 0)
            new_is_v0 = (new_map.lreg == 0) and (lane == 0)

            read_entries[lane] = ReadChannel(
                lane=lane,
                source="old",
                valid=True,
                addr=old_map.old_preg,
                is_v0=old_is_v0 if lane == 0 else None,
            )
            if merge_phase:
                read_entries[lane + 4] = ReadChannel(
                    lane=lane + 4,
                    source="new",
                    valid=True,
                    addr=new_map.new_preg,
                    is_v0=new_is_v0 if lane == 0 else None,
                )
                data = _merge_bytes(old_data, new_data, e8_offset)
                kind = "merged"
            else:
                data = old_data
                kind = "old"

            write_entries[lane] = WriteChannel(
                lane=lane,
                valid=True,
                addr=new_map.new_preg,
                data=data,
                is_v0=new_is_v0 if lane == 0 else None,
                kind=kind,
            )

        expected.read_batches.append(_read_batch(read_entries))
        expected.write_batches.append(_write_batch(write_entries))
        current += len(lanes)

    return expected


def layout_class(txn: ExceptionTxn) -> str:
    if txn.is_indexed:
        return "indexed"
    if txn.is_stride:
        return "stride"
    if txn.is_vlm:
        return "mask"
    if txn.is_whole:
        return "whole"
    if txn.nf > 0:
        return "segment"
    return "normal"
