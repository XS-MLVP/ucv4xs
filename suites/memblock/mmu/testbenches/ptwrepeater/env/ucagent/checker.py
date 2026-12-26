"""Independent reference slots and comparison helpers for PTWRepeaterNB.

The model is written from component_spec.md (P-REQ, P-RESP, P-CLEAR, timing):
each direction holds at most one accepted item, input ready is the inverse of
that direction's output valid, a release edge never refills in the same cycle,
and a delayed clear (2 edges after OR of the five INV inputs, or asynchronous
reset) removes validity with priority over hold and new acceptance. It never
reads DUT internal registers or DUT outputs to construct expected values.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from suites.memblock.mmu.testbenches.ptwrepeater.transactions import Request, Response


@dataclass(frozen=True)
class TrackedItem:
    kind: str
    payload: Any
    accepted_edge: int

    def expected_record(self) -> dict[str, int]:
        if self.kind == "request":
            return {"valid": 1, **self.payload.payload_fields()}
        return self.payload.as_payload()


@dataclass
class StepPrediction:
    expected_pre_state: dict[str, int]
    expected_post_state: dict[str, int]
    expected_qo_payload: dict[str, int] | None
    expected_ro_payload: dict[str, int] | None
    expected_qi_fire: bool
    expected_qo_fire: bool
    expected_ri_fire: bool
    expected_ro_fire: bool
    clear_due: bool
    reset_now: bool
    accepted_request: Request | None = None
    accepted_response: Response | None = None
    delivered_request: TrackedItem | None = None
    delivered_response: TrackedItem | None = None
    cancelled_items: list[TrackedItem] = field(default_factory=list)


class ReferenceSlots:
    """Cycle-level independent model of both single-entry directions."""

    def __init__(self):
        self.req: TrackedItem | None = None
        self.resp: TrackedItem | None = None
        self.inv_pipe = deque([0, 0])
        self.history_known = False
        self.edges: list[StepPrediction] = []

    def mark_history_known(self) -> None:
        self.inv_pipe = deque([0, 0])
        self.history_known = True

    def clear_all(self) -> None:
        self.req = None
        self.resp = None

    def apply_async_reset(self) -> list[TrackedItem]:
        cancelled = [item for item in (self.req, self.resp) if item is not None]
        self.req = None
        self.resp = None
        return cancelled

    def _pre_state(self) -> dict[str, int]:
        return {
            "qi_ready": int(self.req is None),
            "qo_valid": int(self.req is not None),
            "ri_ready": int(self.resp is None),
            "ro_valid": int(self.resp is not None),
        }

    def _post_state(self) -> dict[str, int]:
        return {
            "qi_ready": int(self.req is None),
            "qo_valid": int(self.req is not None),
            "ri_ready": int(self.resp is None),
            "ro_valid": int(self.resp is not None),
        }

    def predict_edge(self, inputs: dict, edge_index: int) -> StepPrediction:
        inv_now = 1 if any(inputs["inv"].values()) else 0
        reset_now = inputs["reset"] == 1
        cancelled: list[TrackedItem] = []
        if reset_now:
            cancelled.extend(self.apply_async_reset())

        pre_req_item = self.req
        pre_resp_item = self.resp
        pre_state = self._pre_state()
        clear_due = bool(self.history_known and self.inv_pipe[0])

        qi_valid = inputs["qi"]["valid"]
        ri_valid = inputs["ri"]["valid"]
        qo_ready = inputs["sink"]["qo_ready"]
        ro_ready = inputs["sink"]["ro_ready"]

        expected_qo_fire = bool(pre_state["qo_valid"] and qo_ready)
        expected_ro_fire = bool(pre_state["ro_valid"] and ro_ready)
        expected_qi_fire = bool(qi_valid and pre_state["qi_ready"])
        expected_ri_fire = bool(ri_valid and pre_state["ri_ready"])

        delivered_request = pre_req_item if expected_qo_fire else None
        delivered_response = pre_resp_item if expected_ro_fire else None
        accepted_request = None
        accepted_response = None
        if expected_qi_fire:
            accepted_request = Request(inputs["qi"]["vpn"], inputs["qi"]["s2xlate"])
        if expected_ri_fire:
            accepted_response = Response.from_mapping(
                {k: v for k, v in inputs["ri"].items() if k != "valid"}
            )

        if reset_now or clear_due:
            if pre_req_item is not None and delivered_request is None:
                cancelled.append(pre_req_item)
            if pre_resp_item is not None and delivered_response is None:
                cancelled.append(pre_resp_item)
            if accepted_request is not None:
                cancelled.append(TrackedItem("request", accepted_request, edge_index))
            if accepted_response is not None:
                cancelled.append(TrackedItem("response", accepted_response, edge_index))
            self.req = None
            self.resp = None
        else:
            if pre_req_item is not None:
                self.req = None if expected_qo_fire else pre_req_item
            elif accepted_request is not None:
                self.req = TrackedItem("request", accepted_request, edge_index)
            else:
                self.req = None
            if pre_resp_item is not None:
                self.resp = None if expected_ro_fire else pre_resp_item
            elif accepted_response is not None:
                self.resp = TrackedItem("response", accepted_response, edge_index)
            else:
                self.resp = None

        self.inv_pipe.popleft()
        self.inv_pipe.append(inv_now)

        prediction = StepPrediction(
            expected_pre_state=pre_state,
            expected_post_state=self._post_state(),
            expected_qo_payload=pre_req_item.expected_record() if pre_req_item else None,
            expected_ro_payload=pre_resp_item.expected_record() if pre_resp_item else None,
            expected_qi_fire=expected_qi_fire,
            expected_qo_fire=expected_qo_fire,
            expected_ri_fire=expected_ri_fire,
            expected_ro_fire=expected_ro_fire,
            clear_due=clear_due,
            reset_now=reset_now,
            accepted_request=accepted_request,
            accepted_response=accepted_response,
            delivered_request=delivered_request,
            delivered_response=delivered_response,
            cancelled_items=cancelled,
        )
        self.edges.append(prediction)
        return prediction


def request_record(valid: int, payload: dict[str, int]) -> dict[str, int]:
    return {
        "valid": int(valid),
        "vpn": int(payload["vpn"]),
        "s2xlate": int(payload["s2xlate"]),
    }


def response_record(valid: int, payload: dict[str, int]) -> dict[str, int]:
    return {"valid": int(valid), **{k: int(v) for k, v in payload.items()}}


def compare_qo(ut_check, matrix_id: str, expected: dict[str, int], actual: dict[str, int]) -> None:
    """Compare a full QO handshake snapshot against the accepted request."""
    ut_check(matrix_id, expected=request_record(expected["valid"], expected), actual=actual)


def compare_ro(ut_check, matrix_id: str, expected: dict[str, int], actual: dict[str, int]) -> None:
    """Compare all 268 response bits plus valid at the RO handshake edge."""
    ut_check(matrix_id, expected=response_record(expected["valid"], expected), actual=actual)
