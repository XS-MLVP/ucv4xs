"""Output sampling and immutable snapshot decoding for PTWFilter_1.

The monitor never drives pins. ``capture`` is synchronous at the single
sampling phase owned by the environment loop and returns an immutable
``CycleSnapshot`` that is shared by comparison and coverage sampling.
"""

from typing import Any, Dict

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import (
    CycleInputs,
    CycleSnapshot,
    FILL_DATA_FIELD_WIDTHS,
    FillObservation,
    HintObservation,
    WalkObservation,
)


def _leaf_at(node: Any, *keys: str) -> Any:
    for key in keys:
        node = node[key]
    return node


def _int_at(node: Any, *keys: str) -> int:
    return _leaf_at(node, *keys).as_int()


def _width_at(node: Any, *keys: str) -> int:
    width = getattr(_leaf_at(node, *keys), "width", None)
    if type(width) is not int or width < 1:
        raise RuntimeError(
            f"sampled value {'.'.join(keys)} does not expose a positive sampled width"
        )
    return width


def decode_snapshot(cycle: int, inputs: CycleInputs, raw: Any) -> CycleSnapshot:
    widths = {
        "fill.valid": _width_at(raw, "fill", "valid"),
        "fill.vector.a": _width_at(raw, "fill", "vector", "a"),
        "fill.vector.b": _width_at(raw, "fill", "vector", "b"),
        "fill.vector.c": _width_at(raw, "fill", "vector", "c"),
        "fill.getGpa.a": _width_at(raw, "fill", "getGpa", "a"),
        "fill.getGpa.b": _width_at(raw, "fill", "getGpa", "b"),
        "fill.getGpa.c": _width_at(raw, "fill", "getGpa", "c"),
        "walk.valid": _width_at(raw, "walk", "valid"),
        "walk.vpn": _width_at(raw, "walk", "vpn"),
        "walk.s2xlate": _width_at(raw, "walk", "s2xlate"),
        "hint.resp.valid": _width_at(raw, "hint", "resp", "valid"),
        "hint.resp.id": _width_at(raw, "hint", "resp", "id"),
        "hint.resp.replay_all": _width_at(raw, "hint", "resp", "replay_all"),
        "hint.fast.valid": _width_at(raw, "hint", "fast", "valid"),
        "hint.fast.id": _width_at(raw, "hint", "fast", "id"),
    }
    for name in FILL_DATA_FIELD_WIDTHS:
        widths[f"fill.data.{name}"] = _width_at(raw, "fill", "data", name)
    for index in range(3):
        widths[f"hint.req{index}.id"] = _width_at(raw, "hint", f"req{index}", "id")
        widths[f"hint.req{index}.full"] = _width_at(raw, "hint", f"req{index}", "full")
    fill_data: Dict[str, int] = {
        name: _int_at(raw, "fill", "data", name)
        for name in FILL_DATA_FIELD_WIDTHS
    }
    fill = FillObservation(
        valid=_int_at(raw, "fill", "valid"),
        data=fill_data,
        vector_a=_int_at(raw, "fill", "vector", "a"),
        vector_b=_int_at(raw, "fill", "vector", "b"),
        vector_c=_int_at(raw, "fill", "vector", "c"),
        get_gpa_a=_int_at(raw, "fill", "getGpa", "a"),
        get_gpa_b=_int_at(raw, "fill", "getGpa", "b"),
        get_gpa_c=_int_at(raw, "fill", "getGpa", "c"),
    )
    walk = WalkObservation(
        valid=_int_at(raw, "walk", "valid"),
        vpn=_int_at(raw, "walk", "vpn"),
        s2xlate=_int_at(raw, "walk", "s2xlate"),
    )
    hint = HintObservation(
        req_id=(
            _int_at(raw, "hint", "req0", "id"),
            _int_at(raw, "hint", "req1", "id"),
            _int_at(raw, "hint", "req2", "id"),
        ),
        req_full=(
            _int_at(raw, "hint", "req0", "full"),
            _int_at(raw, "hint", "req1", "full"),
            _int_at(raw, "hint", "req2", "full"),
        ),
        resp_valid=_int_at(raw, "hint", "resp", "valid"),
        resp_id=_int_at(raw, "hint", "resp", "id"),
        resp_replay_all=_int_at(raw, "hint", "resp", "replay_all"),
        fast_valid=_int_at(raw, "hint", "fast", "valid"),
        fast_id=_int_at(raw, "hint", "fast", "id"),
    )
    return CycleSnapshot(
        cycle=cycle,
        inputs=inputs,
        fill=fill,
        walk=walk,
        hint=hint,
        raw=raw,
        widths=widths,
    )


class PTWFilterMonitor:
    """Capture immutable output snapshots at the agreed sampling phase."""

    def __init__(self, outputs) -> None:
        self._outputs = outputs
        self._snapshots = []

    def capture(self, cycle: int, inputs: CycleInputs) -> CycleSnapshot:
        raw = self._outputs.sample()
        snapshot = decode_snapshot(cycle, inputs, raw)
        self._snapshots.append(snapshot)
        return snapshot

    @property
    def snapshots(self):
        return tuple(self._snapshots)

    def reset(self) -> None:
        self._snapshots.clear()
