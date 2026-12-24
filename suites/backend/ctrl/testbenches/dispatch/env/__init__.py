"""Dispatch DUT environment: transaction API over the real native DUT.

The package is the single environment entry declared by ``workspace.json``.
Binding/ownership lives in ``env/bundle.py``; the driver, same-edge monitor,
checker and the Execution lifecycle live in ``env/dispatch.py``.  Tests use the
``env`` fixture registered by the root ``conftest.py`` and never touch pins.
"""

from toffee import Bundle

from .bundle import (
    INTERFACE_GROUPS,
    BundleDesignError,
    DispatchBundle,
    PortClaim,
    build_dispatch_bundle,
)
from .dispatch import (
    DispatchAcceptance,
    DispatchChecker,
    DispatchDriver,
    DispatchEnv,
    DispatchEnvError,
    DispatchMonitor,
    DispatchOffer,
    DispatchSnapshot,
    make_env,
)
from .txapi import (
    AcceptReceipt,
    DispatchTransactionAPI,
    FinishReceipt,
    IssueReceipt,
    ResponseReceipt,
    TransactionRequest,
    TransactionRequestError,
    build_request,
)

# The environment module itself references the real Toffee Bundle base used by
# env/bundle.py; this is a re-export, not a second binding implementation.
BUNDLE_TYPE = Bundle

__all__ = [
    "BUNDLE_TYPE",
    "INTERFACE_GROUPS",
    "AcceptReceipt",
    "BundleDesignError",
    "DispatchAcceptance",
    "DispatchTransactionAPI",
    "FinishReceipt",
    "IssueReceipt",
    "ResponseReceipt",
    "TransactionRequest",
    "TransactionRequestError",
    "build_request",
    "DispatchBundle",
    "DispatchChecker",
    "DispatchDriver",
    "DispatchEnv",
    "DispatchEnvError",
    "DispatchMonitor",
    "DispatchOffer",
    "DispatchSnapshot",
    "PortClaim",
    "build_dispatch_bundle",
    "make_env",
]
