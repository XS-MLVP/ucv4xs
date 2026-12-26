"""Independent behavioural model for DuplicatedTagArray.

The model is driven only by sampled input fields and its own 8-bank storage
state.  It never reads actual DUT outputs to construct expected values.  The
memory is organised as the eight physical 86-bit banks described in the
design specification; functional writes broadcast to all banks while a
selective MBIST write updates only the selected bank, preserving the
cross-port divergence noted as OBS-MBIST-VIS.

Sampling semantics: a CycleSnapshot is captured at the rising-edge sample
point and contains the inputs applied for that edge together with the DUT
outputs from the state before that edge.  Sequential effects (functional
write, scan step, MBIST register capture, SRAM access and rdataReg update)
are applied after the snapshot comparison, so a read accepted at edge N is
compared against the snapshot at edge N+1 and an MBIST read result is
compared when it becomes visible in the selected bank.

The ECC constants come from the design specification's DTA-ECC statement and
remain inferred until an independent SECDED specification is supplied; this
module implements the stated formula as a characterization model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from transactions import (
    BANK_COUNT,
    CODEWORD_BITS,
    LEGAL_MBIST_ARRAYS,
    ROW_BITS,
    SET_COUNT,
    TAG_BITS,
    ReadRequest,
)


CODEWORD_MASK = (1 << CODEWORD_BITS) - 1
ROW_MASK = (1 << ROW_BITS) - 1
HIGH_SHIFT = CODEWORD_BITS


def _slice_bits(value: int, hi: int, lo: int) -> int:
    return (value >> lo) & ((1 << (hi - lo + 1)) - 1)


def _parity(value: int) -> int:
    return value.bit_count() & 1


def encode_tag(tag: int) -> int:
    """Return the 43-bit codeword for a 36-bit tag per the stated formula."""
    if isinstance(tag, bool) or not isinstance(tag, int):
        raise TypeError(f"tag must be an integer, got {tag!r}")
    if not 0 <= tag < (1 << TAG_BITS):
        raise ValueError(f"tag={tag} does not fit in 36 bits")

    w0 = _parity(_slice_bits(tag, 34, 0) & 0x556AAAD5B)
    w1 = _parity(tag & 0x99B33366D)
    w2 = _parity(_slice_bits(tag, 32, 1) & 0xF1E1E3C7)
    w3 = _parity(_slice_bits(tag, 35, 4) & 0xE03FC07F)
    w4 = _parity(_slice_bits(tag, 25, 11))
    w5 = _parity(_slice_bits(tag, 35, 26))
    ecc_low = (w5 << 5) | (w4 << 4) | (w3 << 3) | (w2 << 2) | (w1 << 1) | w0
    ecc6 = _parity((ecc_low << TAG_BITS) | tag)
    ecc = (ecc6 << 6) | ecc_low
    return ((ecc & 0x7F) << TAG_BITS) | tag


@dataclass(frozen=True, slots=True)
class ModelExpectation:
    """Expected outputs for one snapshot plus obligations for the next edge."""

    ready: int
    ack: int
    outdata: int
    outdata_valid: bool
    # Responses from reads accepted at the previous edge, to compare now.
    read_responses: Mapping[int, tuple[int, tuple[int, int, int, int]]]
    # Reads accepted at this edge; their responses are checked at the next edge.
    accepted_reads: tuple[ReadRequest, ...]
    # Functional write committed at this edge (independent acceptance result).
    write_committed: bool = False
    # MBIST/DFT request captured at this edge (independent acceptance result).
    mbist_captured: bool = False
    # Scan state before this edge (used only to classify coverage phase).
    scan_done: bool = True


@dataclass(frozen=True, slots=True)
class PendingObligations:
    """Outstanding response/ack obligations after the last sampled edge."""

    read_response_ports: tuple[int, ...]
    mbist_ack_pending: bool
    mbist_read_banks: tuple[int, ...]

    def is_empty(self) -> bool:
        return not (
            self.read_response_ports
            or self.mbist_ack_pending
            or self.mbist_read_banks
        )

    def describe(self) -> str:
        parts: list[str] = []
        if self.read_response_ports:
            parts.append(
                "read response(s) pending for port(s) "
                + ", ".join(str(port) for port in self.read_response_ports)
            )
        if self.mbist_ack_pending:
            parts.append("MBIST ack pending for captured request")
        if self.mbist_read_banks:
            parts.append(
                "MBIST read result pending for bank(s) "
                + ", ".join(str(bank) for bank in self.mbist_read_banks)
            )
        return "; ".join(parts) if parts else "none"


class DuplicatedTagArrayModel:
    """Stateful independent reference for functional and MBIST accesses."""

    def __init__(self, *, assume_scanned_zero: bool = True) -> None:
        # Eight physical banks (array 0x20..0x27), each 256 rows of 86 bits.
        self.banks: list[list[int]] = [
            [0 for _ in range(SET_COUNT)] for _ in range(BANK_COUNT)
        ]
        if assume_scanned_zero:
            self.scan_count = SET_COUNT
            self.scan_done = True
        else:
            self.scan_count = 0
            self.scan_done = False

        # MBIST request pipeline registers from MbistPipeDcacheTag.
        self.array_reg = 0
        self.req_reg = 0
        self.all_reg = 0
        self.wen_reg = 0
        self.ren_reg = 0
        self.be_reg = 0
        self.addr_reg = 0
        self.data_reg = 0
        self.addr_rd_reg = 0

        # Per-bank SRAM response pipeline (respReg/rdataReg in SRAMTemplate).
        self.resp_reg: list[int] = [0] * BANK_COUNT
        self.rdata_reg: list[int] = [0] * BANK_COUNT
        self.pending_read_row: list[int | None] = [None] * BANK_COUNT
        self.outdata_updated_banks: set[int] = set()

        # Read accepted at the previous edge: port -> (idx, expected codewords).
        self.pending_read_responses: dict[
            int, tuple[int, tuple[int, int, int, int]]
        ] = {}

        self.checked_edges = 0

    # ------------------------------------------------------------------
    # Expected-value helpers (used by tests and negative controls)
    # ------------------------------------------------------------------
    def bank_row(self, bank: int, set_idx: int) -> int:
        if not 0 <= bank < BANK_COUNT:
            raise ValueError(f"bank={bank} out of range")
        if not 0 <= set_idx < SET_COUNT:
            raise ValueError(f"set_idx={set_idx} out of range")
        return self.banks[bank][set_idx]

    def expected_read_codewords(
        self, port: int, set_idx: int
    ) -> tuple[int, int, int, int]:
        if not 0 <= port < 4:
            raise ValueError(f"read port={port} out of range")
        if not 0 <= set_idx < SET_COUNT:
            raise ValueError(f"set_idx={set_idx} out of range")
        low_bank = self.banks[2 * port][set_idx]
        high_bank = self.banks[2 * port + 1][set_idx]
        return (
            low_bank & CODEWORD_MASK,
            (low_bank >> HIGH_SHIFT) & CODEWORD_MASK,
            high_bank & CODEWORD_MASK,
            (high_bank >> HIGH_SHIFT) & CODEWORD_MASK,
        )

    def _apply_bank_write(
        self, bank: int, set_idx: int, data: int, be_mask: int
    ) -> None:
        row = self.banks[bank][set_idx]
        if be_mask & 0x1:
            row = (row & ~CODEWORD_MASK) | (data & CODEWORD_MASK)
        if be_mask & 0x2:
            row = (row & ~(CODEWORD_MASK << HIGH_SHIFT)) | (
                ((data >> HIGH_SHIFT) & CODEWORD_MASK) << HIGH_SHIFT
            )
        self.banks[bank][set_idx] = row & ROW_MASK

    def _functional_write(
        self, set_idx: int, way_en: int, tag: int
    ) -> None:
        codeword = encode_tag(tag)
        for bank in range(BANK_COUNT):
            local_pair = bank % 2
            low_way_bit = 2 * local_pair
            high_way_bit = low_way_bit + 1
            row = self.banks[bank][set_idx]
            if way_en & (1 << low_way_bit):
                row = (row & ~CODEWORD_MASK) | codeword
            if way_en & (1 << high_way_bit):
                row = (row & ~(CODEWORD_MASK << HIGH_SHIFT)) | (
                    codeword << HIGH_SHIFT
                )
            self.banks[bank][set_idx] = row & ROW_MASK

    # ------------------------------------------------------------------
    # One rising-edge sample and sequential transition
    # ------------------------------------------------------------------
    def step(self, inputs: Mapping[str, int]) -> ModelExpectation:
        reset_in = int(inputs["reset"]) & 1
        write_valid = int(inputs["io_write_valid"]) & 1
        write_idx = int(inputs["io_write_bits_idx"]) & 0xFF
        write_way_en = int(inputs["io_write_bits_way_en"]) & 0xF
        write_tag = int(inputs["io_write_bits_tag"]) & ((1 << TAG_BITS) - 1)

        read_valid = [int(inputs[f"io_read_{p}_valid"]) & 1 for p in range(4)]
        read_idx = [int(inputs[f"io_read_{p}_bits_idx"]) & 0xFF for p in range(4)]

        mbist_req = int(inputs["boreChildrenBd_bore_req"]) & 1
        mbist_all = int(inputs["boreChildrenBd_bore_all"]) & 1
        mbist_array = int(inputs["boreChildrenBd_bore_array"]) & 0x3F
        mbist_writeen = int(inputs["boreChildrenBd_bore_writeen"]) & 1
        mbist_readen = int(inputs["boreChildrenBd_bore_readen"]) & 1
        mbist_be = int(inputs["boreChildrenBd_bore_be"]) & 0x3
        mbist_addr = int(inputs["boreChildrenBd_bore_addr"]) & 0x1FF
        mbist_addr_rd = int(inputs["boreChildrenBd_bore_addr_rd"]) & 0x1FF
        mbist_indata = int(inputs["boreChildrenBd_bore_indata"]) & ROW_MASK

        # State before this edge (also the source of pre-edge outputs).
        old_req_reg = self.req_reg
        old_all_reg = self.all_reg
        old_array_reg = self.array_reg
        old_wen_reg = self.wen_reg
        old_ren_reg = self.ren_reg
        old_be_reg = self.be_reg
        old_data_reg = self.data_reg
        old_addr_rd_reg = self.addr_rd_reg
        old_scan_done = self.scan_done
        old_scan_count = self.scan_count
        old_resp = list(self.resp_reg)
        old_pending = list(self.pending_read_row)
        old_rdata = list(self.rdata_reg)
        old_outdata_updated = set(self.outdata_updated_banks)
        pending_read_responses = dict(self.pending_read_responses)

        # --------------------------------------------------------------
        # Expected outputs at the current snapshot (pre-edge state).
        # --------------------------------------------------------------
        if reset_in:
            ready_expected = 0
            ack_expected = 0
            outdata_expected = 0
            outdata_valid = False
        else:
            ready_expected = 0 if not old_scan_done else (0 if write_valid else 1)
            ack_expected = old_req_reg
            selected_bank_old = (
                old_array_reg - 0x20
                if old_array_reg in LEGAL_MBIST_ARRAYS
                else None
            )
            outdata_valid = (
                selected_bank_old is not None
                and selected_bank_old in old_outdata_updated
            )
            outdata_expected = (
                old_rdata[selected_bank_old] & ROW_MASK
                if selected_bank_old is not None
                else 0
            )

        accepted_reads: list[ReadRequest] = []
        write_committed = False
        mbist_captured = False
        new_rdata = list(old_rdata)
        new_resp = [0] * BANK_COUNT
        new_pending_rows: list[int | None] = [None] * BANK_COUNT
        new_outdata_updated: set[int] = set()
        new_pending_read_responses: dict[
            int, tuple[int, tuple[int, int, int, int]]
        ] = {}

        # --------------------------------------------------------------
        # Sequential state update for this edge.
        # --------------------------------------------------------------
        if reset_in:
            # Asynchronous reset clears control/response registers.  The SRAM
            # rows are not reset, but while reset is high rst_cnt=0 and wen=1,
            # so a clock edge writes zero to set 0 if the clock keeps toggling.
            for bank in range(BANK_COUNT):
                self.banks[bank][0] = 0
            self.scan_count = 0
            self.scan_done = False
            self.array_reg = 0
            self.req_reg = 0
            self.all_reg = 0
            self.wen_reg = 0
            self.ren_reg = 0
            self.be_reg = 0
            self.addr_reg = 0
            self.data_reg = 0
            self.addr_rd_reg = 0
            self.resp_reg = [0] * BANK_COUNT
            self.pending_read_row = [None] * BANK_COUNT
            self.rdata_reg = new_rdata
            self.outdata_updated_banks = set()
            self.pending_read_responses = {}
        else:
            # rdataReg updates from the previous respReg/pending at this edge.
            for bank in range(BANK_COUNT):
                if old_resp[bank] and old_pending[bank] is not None:
                    new_rdata[bank] = old_pending[bank] & ROW_MASK
                    new_outdata_updated.add(bank)

            if old_req_reg:
                # MBIST ack was high during the cycle before this edge.
                for bank in range(BANK_COUNT):
                    selected = bool(old_all_reg) or (
                        old_array_reg == 0x20 + bank
                    )
                    if not selected:
                        continue
                    set_idx = old_addr_rd_reg & 0xFF
                    if old_ren_reg:
                        new_pending_rows[bank] = self.banks[bank][set_idx]
                        new_resp[bank] = 1
                    if old_wen_reg:
                        self._apply_bank_write(
                            bank, set_idx, old_data_reg, old_be_reg
                        )
            else:
                if not old_scan_done:
                    scan_set = old_scan_count & 0xFF
                    for bank in range(BANK_COUNT):
                        self.banks[bank][scan_set] = 0
                    self.scan_count = old_scan_count + 1
                    self.scan_done = self.scan_count >= SET_COUNT
                else:
                    if write_valid:
                        self._functional_write(
                            write_idx, write_way_en, write_tag
                        )
                        write_committed = True
                    else:
                        for port in range(4):
                            if read_valid[port]:
                                request = ReadRequest(
                                    port=port, idx=read_idx[port]
                                )
                                accepted_reads.append(request)
                                new_pending_read_responses[port] = (
                                    request.idx,
                                    self.expected_read_codewords(
                                        port, request.idx
                                    ),
                                )

            # MBIST request capture registers at this edge.
            activated = bool(mbist_all) or (
                bool(mbist_req) and mbist_array in LEGAL_MBIST_ARRAYS
            )
            new_array_reg = old_array_reg
            new_all_reg = old_all_reg
            new_wen_reg = old_wen_reg
            new_ren_reg = old_ren_reg
            new_be_reg = old_be_reg
            new_addr_reg = self.addr_reg
            new_data_reg = old_data_reg
            new_addr_rd_reg = old_addr_rd_reg
            if activated:
                mbist_captured = True
                new_array_reg = mbist_array
                new_all_reg = mbist_all
                new_wen_reg = mbist_writeen
                new_ren_reg = mbist_readen
            if activated and (mbist_readen or mbist_writeen):
                new_be_reg = mbist_be
                new_addr_reg = mbist_addr
                new_data_reg = mbist_indata
                new_addr_rd_reg = mbist_addr_rd

            self.array_reg = new_array_reg
            self.req_reg = mbist_req
            self.all_reg = new_all_reg
            self.wen_reg = new_wen_reg
            self.ren_reg = new_ren_reg
            self.be_reg = new_be_reg
            self.addr_reg = new_addr_reg
            self.data_reg = new_data_reg
            self.addr_rd_reg = new_addr_rd_reg
            self.resp_reg = new_resp
            self.pending_read_row = new_pending_rows
            self.rdata_reg = new_rdata
            self.outdata_updated_banks = new_outdata_updated
            self.pending_read_responses = new_pending_read_responses

        self.checked_edges += 1
        return ModelExpectation(
            ready=ready_expected,
            ack=ack_expected,
            outdata=outdata_expected,
            outdata_valid=outdata_valid,
            read_responses=pending_read_responses,
            accepted_reads=tuple(accepted_reads),
            write_committed=write_committed,
            mbist_captured=mbist_captured,
            scan_done=old_scan_done,
        )

    def pending_obligations(self) -> PendingObligations:
        """Return the concrete response/ack obligations still owed."""
        return PendingObligations(
            read_response_ports=tuple(sorted(self.pending_read_responses)),
            mbist_ack_pending=bool(self.req_reg),
            mbist_read_banks=tuple(
                bank for bank, pending in enumerate(self.resp_reg) if pending
            ),
        )

    def has_pending_obligations(self) -> bool:
        return not self.pending_obligations().is_empty()

    # Backwards-compatible alias used by earlier environment checks.
    def has_pending_mbist(self) -> bool:
        return self.has_pending_obligations()


__all__ = [
    "DuplicatedTagArrayModel",
    "ModelExpectation",
    "PendingObligations",
    "encode_tag",
]
