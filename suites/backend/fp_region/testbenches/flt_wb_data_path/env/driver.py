"""Single-owner driver for the FltWbDataPath source bundle.

The driver subclasses Toffee ``SignalDriver`` so the active ``Execution``
reactor owns every source leaf. It also uses the bundle ledger in
``env/bundle.py`` so a duplicate claim is reported even before an ``Execution``
is entered. Scenarios drive through this driver only; the package layout keeps
the physical pin write out of the tests.

The request object itself is defined in ``env/transaction.py`` so the field
contract (unknown/missing field, range and legal-domain checks) has exactly one
source of truth.
"""

from toffee import SignalDriver

from .bundle import ClaimConflictError, FltWbDataPathPorts  # noqa: F401 (re-export)
from .transaction import SourceRequest, coerce_request


class FltWbSourceDriver(SignalDriver):
    """Single owner of the nine source bundles."""

    def __init__(self, ports, *, name="fltwb_sources"):
        self.ports = ports
        super().__init__(ports.source_leaves(), name=name)

    async def __aenter__(self):
        self.ports.claim_inputs(self)
        try:
            return await super().__aenter__()
        except BaseException:
            self.ports.release_inputs(self)
            raise

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            await super().__aexit__(exc_type, exc, traceback)
        finally:
            self.ports.release_inputs(self)

    async def send(self, request):
        """Drive one validated source request.

        This interface has no input-acceptance handshake, so the returned
        completion is the already-performed drive; callers that advance time do
        so through the clock/reset owner, not through this driver.
        """
        req = coerce_request(request)
        self.drive_source(req.source, req.wen, req.pdest, req.data)
        return None

    def drive_source(self, source, wen, pdest, data):
        self.ports.drive_source(source, wen, pdest=pdest, data=data)
