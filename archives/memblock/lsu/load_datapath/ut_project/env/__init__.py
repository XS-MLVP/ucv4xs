"""LoadUnitDataPath transaction environment package.

Port binding, direction/width checks and ownership live in env.bundle; the
unique driver, same-edge monitor, async environment fixture and coverage
sampling hook are exported here for root conftest registration.
"""

from .bundle import (
    BoundChannel,
    BundleContractError,
    BundleDirectionError,
    BundleFieldError,
    BundleWidthError,
    CHANNEL_SPECS,
    ChannelSpec,
    Claim,
    DutChannels,
    PortClaimError,
    PortField,
    PortOwnership,
    UndeclaredPortError,
    bind_channel,
    bind_dut_channels,
    declared_fields,
    exported_pins,
    validate_exported_port_set,
)
from .coverage_binding import CoverageRecorder
from .driver import LoadUnitDataPathDriver
from .env import LoadUnitDataPathEnv
from .monitor import make_monitor, make_snapshot_capture

__all__ = [
    "BoundChannel",
    "BundleContractError",
    "ChannelSpec",
    "BundleDirectionError",
    "BundleFieldError",
    "BundleWidthError",
    "CHANNEL_SPECS",
    "Claim",
    "CoverageRecorder",
    "DutChannels",
    "LoadUnitDataPathDriver",
    "LoadUnitDataPathEnv",
    "PortClaimError",
    "PortField",
    "PortOwnership",
    "UndeclaredPortError",
    "bind_channel",
    "bind_dut_channels",
    "declared_fields",
    "exported_pins",
    "make_monitor",
    "make_snapshot_capture",
    "validate_exported_port_set",
]
