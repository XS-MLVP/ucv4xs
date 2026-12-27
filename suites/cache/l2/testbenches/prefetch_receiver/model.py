"""Pre-drive leaf characterization for public-292ba8ef6 / DefaultConfig.

P-VALID, P-ADDRESS and P-SOURCE in docs/spec/design/prefetch_receiver.md
trace to the supplied RTL2Spec design document (lines 90-136). The relations
are candidates derived from the delivered implementation. Product legality
and an independent product oracle remain OPEN-CONTRACT-01. Parent sampling,
acceptance and consumption remain OPEN-PARENT-01, and system four-state
semantics remain OPEN-X-01.

Each expectation belongs to a single submitted WindowInputs snapshot.
Dimension and value checks are for complete, known, unsigned two-state
vectors. The caller passes that same request and its expectation to the
existing Agent before drive. The Agent and checker bind them to the stable
window index. This model has no cross-window state or pending obligations.
"""

from .transactions import WindowInputs, WindowOutputs


# P-VALID candidate table, ordered as (enable, recv_valid).
_QUALIFICATION = (
    (0, 0),
    (0, 1),
)

# P-ADDRESS candidate bit table, expressed as mixed-radix byte-address fields.
_BYTES_PER_LINE = 64
_SET_FIELD_VALUES = 1024
_TAG_FIELD_VALUES = 2**32


def expected_window(request: WindowInputs) -> WindowOutputs:
    """Return candidate qualification and all three payload fields for this input."""
    if not isinstance(request, WindowInputs):
        raise TypeError("request must be WindowInputs with all four fields")
    request.validate()

    # Input address is a 64-bit byte-address bit pattern. Remove the 6-bit
    # byte offset to get a line number, then split off the 10-bit set index.
    # Reduce the remaining line-group number to a 32-bit tag digit. The
    # discarded upper quotient accounts for the 16 ignored upper address bits.
    line_number = request.address // _BYTES_PER_LINE
    line_group, set_index = divmod(line_number, _SET_FIELD_VALUES)
    tag = line_group % _TAG_FIELD_VALUES

    # P-SOURCE uses the current full 5-bit encoding, including when valid is low.
    valid = _QUALIFICATION[request.enable][request.recv_valid]
    return WindowOutputs(valid, tag, set_index, request.source)


# Fixed expectations for later model self-checks. Keep these independent of
# expected_window and its constants, so a change in the calculation is visible.
# CK-COVER-CONCURRENT in the project design spec, windows 0..4. The two low
# windows carry nonzero payloads and set source bit 4. Every reopened payload
# field differs from both its immediate predecessor and the prior open window.
CONCURRENT_WINDOWS = (
    (
        WindowInputs(1, 1, 0x0123800000010055, 0x01),
        WindowOutputs(1, 0x80000001, 0x001, 0x01),
    ),
    (
        WindowInputs(0, 1, 0x4567400000024082, 0x12),
        WindowOutputs(0, 0x40000002, 0x102, 0x12),
    ),
    (
        WindowInputs(1, 1, 0xABCD2000000480FF, 0x03),
        WindowOutputs(1, 0x20000004, 0x203, 0x03),
    ),
    (
        WindowInputs(1, 0, 0x432110000008C100, 0x14),
        WindowOutputs(0, 0x10000008, 0x304, 0x14),
    ),
    (
        WindowInputs(1, 1, 0x8000080000100173, 0x05),
        WindowOutputs(1, 0x08000010, 0x005, 0x05),
    ),
)

# CASE-VALID in the verification spec. Hold the payload from window 0 fixed
# across all four controls to isolate wrong masks, single-input rules and OR.
QUALIFICATION_WINDOWS = (
    (WindowInputs(0, 0, 0x0123800000010055, 0x01), WindowOutputs(0, 0x80000001, 1, 1)),
    (WindowInputs(0, 1, 0x0123800000010055, 0x01), WindowOutputs(0, 0x80000001, 1, 1)),
    (WindowInputs(1, 0, 0x0123800000010055, 0x01), WindowOutputs(0, 0x80000001, 1, 1)),
    CONCURRENT_WINDOWS[0],
)

# CASE-ADDRESS in the verification spec. One-hot bits 5/6, 15/16 and 47/48
# distinguish offsets, ignored-bit leakage and field truncation. The all-ones
# vector requires the full width of both fields.
ADDRESS_BOUNDARY_WINDOWS = (
    (WindowInputs(1, 1, 1 << 5, 0), WindowOutputs(1, 0, 0, 0)),
    (WindowInputs(1, 1, 1 << 6, 0), WindowOutputs(1, 0, 0x001, 0)),
    (WindowInputs(1, 1, 1 << 15, 0), WindowOutputs(1, 0, 0x200, 0)),
    (WindowInputs(1, 1, 1 << 16, 0), WindowOutputs(1, 0x00000001, 0, 0)),
    (WindowInputs(1, 1, 1 << 47, 0), WindowOutputs(1, 0x80000000, 0, 0)),
    (WindowInputs(1, 1, 1 << 48, 0), WindowOutputs(1, 0, 0, 0)),
    (
        WindowInputs(1, 1, 0xFFFFFFFFFFFFFFFF, 0x1F),
        WindowOutputs(1, 0xFFFFFFFF, 0x3FF, 0x1F),
    ),
)

# CASE-SOURCE in the verification spec. Keep control and address fixed while
# changing only the high source bit. Zeroing, high-bit truncation or reversal
# changes the nonzero answer, while the other three expected fields stay fixed.
SOURCE_WINDOWS = (
    (WindowInputs(0, 1, 0x0123800000010055, 0x00), WindowOutputs(0, 0x80000001, 1, 0x00)),
    (WindowInputs(0, 1, 0x0123800000010055, 0x10), WindowOutputs(0, 0x80000001, 1, 0x10)),
)
