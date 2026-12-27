"""Input-derived CDP expectations for the supplied DefaultConfig closure."""

from .transactions import BANK_WIDTHS, LINE_BYTES, PAGE_BYTES, L2Request, Mbist, TlbResponse


class OracleDomainError(ValueError):
    """The provided history does not define an independent expected result."""


def physical_line(vaddr: int, response: TlbResponse) -> int:
    """Compute O-CDP-MAPPING from a planned VA and its external page mapping.

    Both inputs are byte addresses. The peer pairs the response with the planned
    page/attempt, and each line in that page uses its own original VA offset.
    The clean-response guard limits the sample domain. PMP and filter decisions
    belong to the scenario's separate handoff plan.
    """
    if response.miss or response.gpf or response.pf or response.af or response.pbmt != 0:
        raise OracleDomainError("a clean mapped page is required for a physical-line expectation")
    if (not isinstance(vaddr, int) or isinstance(vaddr, bool)
            or not 0 <= vaddr < 1 << 50 or vaddr % LINE_BYTES):
        raise OracleDomainError("the planned virtual address must be a 50-bit aligned byte address")
    physical_page_base = response.paddr - response.paddr % PAGE_BYTES
    page_offset = vaddr % PAGE_BYTES
    return (physical_page_base + page_offset) // LINE_BYTES


def l2_handoff(vaddr: int, response: TlbResponse, depth: int) -> L2Request:
    """Encode an already planned eligible handoff, with depth from its input candidate.

    The physical line comes from O-CDP-MAPPING. Its tag/set packing and fixed
    sidebands characterize CP-CDP-L2-RESULT for the supplied closure.
    """
    tag, index = divmod(physical_line(vaddr, response), 1024)
    return L2Request(tag, index, vaddr=0, need_t=False, source=0, pf_source=0x10, depth=depth)


class SRAMHistory:
    """O-CDP-STORE for explicit writes in the isolated supplied SRAM model.

    A bank/row holds four fragments in ascending mask-bit order. Each fragment
    stays unknown until a selected, unheld write enables it. Row selection,
    write gating and fragment widths come from CP-CDP-SRAM-ACCESS.
    """

    def __init__(self):
        self._rows: dict[tuple[int, int], tuple[int | None, ...]] = {}

    def clear(self):
        """Forget the verified history when the local isolation window ends."""
        self._rows.clear()

    def require_known(self, command: Mbist):
        """Preflight an explicit read without updating history."""
        key = command.bank, command.row
        fragments = self._rows.get(key, (None,) * 4)
        unknown = [index for index, value in enumerate(fragments) if value is None]
        if unknown:
            raise OracleDomainError(
                f"MBIST read {command.uid} bank/row {key} contains unwritten data in fragments {unknown}"
            )
        return fragments

    def apply(self, command: Mbist) -> int | None:
        """Return the read trigger's frozen word or apply an explicit write."""
        width = BANK_WIDTHS[command.bank] // 4
        if command.read:
            return sum(value << (index * width)
                       for index, value in enumerate(self.require_known(command)))
        if not command.selected or command.hold or not command.mask:
            return None

        key = command.bank, command.row
        fragment_mask = (1 << width) - 1
        previous = self._rows.get(key, (None,) * 4)
        self._rows[key] = tuple(
            (command.data >> (index * width)) & fragment_mask if command.mask & (1 << index) else value
            for index, value in enumerate(previous)
        )
        return None
