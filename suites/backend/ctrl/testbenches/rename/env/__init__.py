"""Declared DUT environment package for the Rename Toffee UT.

workspace.json registers duts.Rename.environment as this module. It owns the
transaction-level environment built on the real native DUT:

* env.runtime starts pytest under the loader/RUNPATH that the verified native
  package declares, so dut.Rename can be imported by an interpreter whose own
  process libc is older than the build toolchain (see that module).
* env.bundle declares the independent port contract (env/ports.tsv, 1786 ports
  from appendix A of inputs/docs/Rename.md), binds all real DUT ports through
  Toffee Bundle, checks width/direction, and enforces exactly one driver per
  input and one monitor per output.
* env.environment adds the single ingress driver, the same-edge sampling
  monitor, the direct-mode egress Scoreboard and the open/offer/step/close
  lifecycle on top of that binding.
* env.transaction declares the stable request/emit transaction API and the
  ingress legal-domain schema (field set and widths from the independent port
  contract, not from the DUT's live pin values).

This package must never provide a Python stand-in for the RTL DUT. The real
native dut.Rename.DUTRename is constructed with the requested seed on its
simulator argv, registered with Toffee via toffee_register_dut, reset and
finished exactly once by the root conftest.py native_dut fixture, which is the
single fixture registration point for the project.

The bundle, transaction and environment names are resolved lazily so importing
env.runtime during pytest start-up does not require Toffee to be importable
yet. Importing this package does not claim that any DUT behavior has been
verified.
"""

__all__ = [
    "INPUT",
    "OUTPUT",
    "ROLE_DRIVER",
    "ROLE_MONITOR",
    "PortSpec",
    "PortContractError",
    "MissingPortError",
    "UnexpectedPortError",
    "PortWidthError",
    "PortDirectionError",
    "OwnershipError",
    "ClaimRegistry",
    "DUTPortBinding",
    "DEFAULT_DRIVERS",
    "DEFAULT_MONITORS",
    "load_port_specs",
    "bind_dut",
    "DIRECT_PASS_THROUGH_FIELDS",
    "SSIT_EGRESS_FIELDS",
    "DEFERRED_EGRESS_FIELDS",
    "CycleObservation",
    "OfferResult",
    "CheckReport",
    "RenameIngressDriver",
    "EgressChecker",
    "RenameEnvironment",
    "LANES",
    "SSIT_FIELDS",
    "RenameTransactionError",
    "LaneSchema",
    "IngressSchema",
    "RenameRequest",
    "RenameAttempt",
    "build_ingress_schema",
    "is_lane_controlled_port",
]

_BUNDLE_NAMES = {
    "INPUT",
    "OUTPUT",
    "ROLE_DRIVER",
    "ROLE_MONITOR",
    "PortSpec",
    "PortContractError",
    "MissingPortError",
    "UnexpectedPortError",
    "PortWidthError",
    "PortDirectionError",
    "OwnershipError",
    "ClaimRegistry",
    "DUTPortBinding",
    "DEFAULT_DRIVERS",
    "DEFAULT_MONITORS",
    "load_port_specs",
    "bind_dut",
}

_TRANSACTION_NAMES = {
    "LANES",
    "SSIT_FIELDS",
    "RenameTransactionError",
    "LaneSchema",
    "IngressSchema",
    "RenameRequest",
    "RenameAttempt",
    "build_ingress_schema",
    "is_lane_controlled_port",
}


def __getattr__(name):
    if name in _BUNDLE_NAMES:
        from . import bundle

        return getattr(bundle, name)
    if name in _TRANSACTION_NAMES:
        from . import transaction

        return getattr(transaction, name)
    if name in __all__:
        from . import environment

        return getattr(environment, name)
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
