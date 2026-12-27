"""The sole writer for the clockless RXRSP leaf."""

from .bundle import INPUT_PORTS
from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest


IDLE_REQUEST = RxrspRequest(
    valid=0, src_id=0, txn_id=0, opcode=0, resp_err=0,
    resp=0, db_id=0, pcrd_type=0, trace_tag=0,
)


def reset_to_idle(bundle, owner):
    """Drive all nine inputs to a deterministic idle before monitor evaluation."""
    bundle.write_inputs(owner, {pin: 0 for _, pin, _ in INPUT_PORTS})


class Driver:
    """Commit one vector inside the agent's serialized Execution transaction.

    RXRSP accepts stable levels without a handshake. A synchronous write
    callback keeps the complete vector together before the monitor requests
    the combinational phase.
    """

    def __init__(self, bundle):
        self._bundle = bundle
        self._owner = object()
        self._driven = []
        self._bundle.claim_inputs(self._owner)

    @property
    def positions(self):
        return tuple(self._driven)

    def drive(self, drive, *, idle=False):
        if drive.position != len(self._driven):
            raise AssertionError(f"RXRSP drive out of order or duplicated: {drive.position}")
        if idle:
            assert drive.position == 0 and drive.request == IDLE_REQUEST, "invalid RXRSP idle plan"
            reset_to_idle(self._bundle, self._owner)
        else:
            values = {pin: getattr(drive.request, name) for name, pin, _ in INPUT_PORTS}
            self._bundle.write_inputs(self._owner, values)
        self._driven.append(drive.position)
        return drive.position

    def close(self):
        self._bundle.release_inputs(self._owner)
