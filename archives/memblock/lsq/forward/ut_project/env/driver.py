"""Single-owner input driver for ForwardModule.

The driver subclasses Toffee SignalDriver so Execution's reactor enforces
unique signal ownership and rejects driving DUT outputs. It owns every data
input leaf of the real DUT (clock is owned by the XClock backend) and exposes
explicit drive methods for the transaction environment.

Why not a generic SyncSingleCycleDriver/AsyncDriver: ForwardModule has no
ready handshake, a three-phase S0 request -> S1 paddr/s1Kill -> S2 response
pipeline and side-band store/UQ/ctrlInfo inputs. The environment schedules a
single cycle at a time, and this driver performs the actual leaf-level drives
through the strict Bundle views (no test touches physical pins).
"""

from __future__ import annotations

from typing import Any

from toffee import SignalDriver

from transactions import (
    CtrlInfo,
    LoadQuery,
    LoadRequest,
    SqPtr,
    StoreEntry,
    UnalignEntry,
    zero_tree,
)

_UNSET = object()


def _sq_ptr_mapping(ptr: SqPtr) -> dict[str, int]:
    return {"first_flag": ptr.first_flag, "second_flag": ptr.second_flag, "value": ptr.value}


def _zero_sq_ptr() -> dict[str, int]:
    return {"first_flag": 0, "second_flag": 0, "value": 0}


class ForwardInputDriver(SignalDriver[LoadQuery]):
    """Owns and drives all non-clock input ports through bound Bundles."""

    def __init__(self, bundle: Any, clock: Any, *, name: str = "forward.inputs") -> None:
        self.bundle = bundle
        self.clock = clock
        signals = tuple(signal for _, signal in bundle.input_bundle.leaves())
        super().__init__(signals, name=name)
        self._env = None

    def attach_env(self, environment: Any) -> None:
        self._env = environment

    # ------------------------------------------------------------------
    # Low-level bound-leaf helpers
    # ------------------------------------------------------------------
    def _node(self, *path: str) -> Any:
        node: Any = self.bundle.bundle
        for part in path:
            node = node[part]
        return node

    def _sub(self, *path: str) -> Any:
        return self.bundle.sub_bundle(*path)

    async def send(self, request, expected=_UNSET):
        """Synchronously wait for S0 input acceptance (not response completion).

        Accepts a ``LoadRequest(query, expected)`` or a ``(query, expected)``
        pair where ``expected`` is the explicit independent ExpectedResponse
        (or None only for an s1_kill query). Returns the TransactionHandle in
        the accepted state; response delivery must still be collected with
        ``env.receive(handle)`` / ``env.offer(...)``.
        """
        if self._env is None:
            raise RuntimeError(
                "ForwardInputDriver is not attached to a ForwardModuleEnvironment; "
                "use env.submit()/env.offer() or attach through env.start()"
            )
        if isinstance(request, LoadRequest):
            if expected is not _UNSET:
                raise TypeError(
                    "driver.send(LoadRequest) does not accept a second expected argument"
                )
            query = request.query
            expected_response = request.expected
        elif isinstance(request, LoadQuery):
            if expected is _UNSET:
                raise ValueError(
                    "driver.send(query) requires an explicit expected argument "
                    "(ExpectedResponse, or None only for an s1_kill query); "
                    "pair them with LoadRequest(query, expected)"
                )
            query = request
            expected_response = expected
        else:
            raise TypeError(
                "driver.send requires a LoadQuery or LoadRequest, "
                f"got {type(request).__name__}"
            )
        return await self._env._send_from_driver(query, expected_response)

    # ------------------------------------------------------------------
    # Initial/idle drive
    # ------------------------------------------------------------------
    def drive_all_zero_inputs(self) -> None:
        """Drive every non-clock input leaf to zero (unknown-state baseline)."""
        zero = zero_tree(self.bundle.input_bundle.sample().as_dict())
        self.bundle.drive_inputs(zero)

    # ------------------------------------------------------------------
    # Query lane input cycle
    # ------------------------------------------------------------------
    def drive_query_cycle(
        self,
        lane: int,
        s0: LoadQuery | None,
        s1: LoadQuery | None,
    ) -> None:
        """Drive S0 request and S1 paddr/s1Kill values for one lane/cycle."""
        lane_node = self._node("query", f"lane_{lane}")
        s0_node = lane_node["s0_req"]
        if s0 is None:
            s0_mapping = {
                "valid": 0,
                "vaddr": 0,
                "sq_idx": _zero_sq_ptr(),
                "size": 0,
                "load_wait_bit": 0,
                "load_wait_strict": 0,
                "wait_sq_idx": _zero_sq_ptr(),
            }
        else:
            s0_mapping = {
                "valid": 1,
                "vaddr": s0.vaddr,
                "sq_idx": _sq_ptr_mapping(s0.sq_idx),
                "size": s0.size,
                "load_wait_bit": s0.load_wait_bit,
                "load_wait_strict": s0.load_wait_strict,
                "wait_sq_idx": _sq_ptr_mapping(s0.wait_sq_idx),
            }
        s0_node.drive(s0_mapping)
        lane_node["s1_req"].drive({"paddr": 0 if s1 is None else s1.s1_paddr})
        lane_node["s1_kill"].Set(0 if s1 is None else s1.s1_kill)

    # ------------------------------------------------------------------
    # Store bank
    # ------------------------------------------------------------------
    def drive_store_data(self, entry: StoreEntry) -> None:
        self._sub("store_bank", f"slot_{entry.slot}", "data").drive(entry.data_mapping())

    def drive_store_ctrl(self, entry: StoreEntry) -> None:
        self._sub("store_bank", f"slot_{entry.slot}", "ctrl").drive(entry.ctrl_mapping())

    def drive_store(self, entry: StoreEntry) -> None:
        self.drive_store_data(entry)
        self.drive_store_ctrl(entry)

    def clear_store_bank(self) -> None:
        from transactions import STORE_SLOT_COUNT

        for slot in range(STORE_SLOT_COUNT):
            idle = StoreEntry.idle(slot)
            self.drive_store_data(idle)
            self.drive_store_ctrl(idle)

    # ------------------------------------------------------------------
    # UnalignQueue and ctrlInfo
    # ------------------------------------------------------------------
    def drive_unalign(self, entry: UnalignEntry) -> None:
        self._sub("unalign", f"entry_{entry.index}").drive(entry.entry_mapping())
        self._node("unalign_valid", f"valid_{entry.index}").Set(entry.valid)

    def drive_ctrl_info(self, info: CtrlInfo) -> None:
        self._sub("ctrl_info").drive(info.mapping())


__all__ = ["ForwardInputDriver"]
