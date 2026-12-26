"""Independent reference model for L2TlbPrefetch.

The model is written from the provided specification
(``L2TlbPrefetch/component_spec.md`` P-SEND, P-HISTORY, P-MODE and
``ut_project/docs/spec/design/L2TlbPrefetch.md``).  It never reads DUT state or
actual DUT outputs to form expected values.
"""

from dataclasses import dataclass

from suites.memblock.mmu.testbenches.l2pf.transactions import (
    CANDIDATE_HIGH_WIDTH,
    HISTORY_DEPTH,
    VPN_WIDTH,
)


def expected_s2xlate(*, priv_virt, vsatp_mode, hgatp_mode):
    """Independent combinational translation-code oracle (P-MODE)."""
    if not priv_virt:
        return 0
    high = 1 if hgatp_mode != 0 else 0
    low = 1 if vsatp_mode != 0 else 0
    return (high << 1) | low


def candidate_vpn(in_vpn):
    """Independent candidate arithmetic: high 35 bits + 1 modulo 2^35, << 3."""
    high = ((in_vpn >> 3) + 1) & ((1 << CANDIDATE_HIGH_WIDTH) - 1)
    return high << 3


def candidate_high(in_vpn):
    return ((in_vpn >> 3) + 1) & ((1 << CANDIDATE_HIGH_WIDTH) - 1)


@dataclass(frozen=True)
class ModelState:
    v: int = 0
    next_req: int | None = None
    old_reqs: tuple = (0, 0, 0, 0)
    old_valids: tuple = (0, 0, 0, 0)
    index: int = 0
    handshake_ordinal: int = 0
    flushed_highs: frozenset = frozenset()


@dataclass(frozen=True)
class CycleExpectation:
    pre_valid: int
    pre_vpn: int | None
    pre_s2xlate: int
    handshake: bool
    hit: bool
    candidate: int | None
    candidate_high: int | None
    flush: bool
    flush_source: str | None
    post_valid: int
    post_vpn: int | None
    post_s2xlate: int
    next_state: ModelState
    is_reset: bool
    special_event: str | None
    handshake_ordinal: int | None


class L2TlbPrefetchModel:
    """Executable per-edge reference model with compare-before-write order."""

    def __init__(self):
        self.state = ModelState()

    def reset(self):
        self.state = ModelState()

    def predict(self, inputs):
        """Predict pre-edge outputs and the post-edge state for one cycle.

        ``inputs.reset`` is driven during the low phase before this edge, so
        the asynchronous reset has already cleared the request valid bit when
        the pre-edge snapshot is taken.
        """
        s2xlate = expected_s2xlate(
            priv_virt=inputs.priv_virt,
            vsatp_mode=inputs.vsatp_mode,
            hgatp_mode=inputs.hgatp_mode,
        )
        if inputs.reset:
            next_state = ModelState()
            return CycleExpectation(
                pre_valid=0,
                pre_vpn=None,
                pre_s2xlate=s2xlate,
                handshake=False,
                hit=False,
                candidate=None,
                candidate_high=None,
                flush=bool(inputs.flush),
                flush_source=inputs.flush_source,
                post_valid=0,
                post_vpn=None,
                post_s2xlate=s2xlate,
                next_state=next_state,
                is_reset=True,
                special_event=None,
                handshake_ordinal=None,
            )

        st = self.state
        pre_valid = int(st.v)
        pre_vpn = st.next_req if pre_valid else None
        if pre_valid and pre_vpn is None:
            raise AssertionError("reference model has valid request with unknown address")

        cand = candidate_vpn(inputs.in_vpn) if inputs.in_valid else None
        cand_high = candidate_high(inputs.in_vpn) if inputs.in_valid else None

        hit = False
        if inputs.in_valid:
            hit = any(
                st.old_valids[i] and ((st.old_reqs[i] >> 3) == cand_high)
                for i in range(HISTORY_DEPTH)
            )

        handshake = bool(pre_valid and inputs.out_ready)
        flush = bool(inputs.flush)

        new_reqs = list(st.old_reqs)
        new_valids = list(st.old_valids)
        new_index = st.index
        if handshake:
            new_reqs[st.index] = pre_vpn
            new_index = (st.index + 1) % HISTORY_DEPTH
        if flush:
            new_valids = [0, 0, 0, 0]
        elif handshake:
            new_valids[st.index] = 1

        new_next_req = cand if inputs.in_valid else st.next_req
        if flush:
            v_next = 0
        else:
            accept_candidate = bool(inputs.in_valid and not hit)
            hold_blocked = bool(pre_valid and not handshake)
            v_next = 1 if (accept_candidate or hold_blocked) else 0
        post_vpn = new_next_req if v_next else None

        if flush:
            next_ordinal = 0
        elif handshake:
            next_ordinal = st.handshake_ordinal + 1
        else:
            next_ordinal = st.handshake_ordinal

        flushed_highs = set(st.flushed_highs)
        if flush:
            for i in range(HISTORY_DEPTH):
                if st.old_valids[i]:
                    flushed_highs.add(st.old_reqs[i] >> 3)
            if pre_valid and pre_vpn is not None:
                flushed_highs.add(pre_vpn >> 3)

        special_event = None
        if (
            handshake
            and inputs.in_valid
            and st.old_valids[st.index]
            and ((st.old_reqs[st.index] >> 3) == cand_high)
        ):
            special_event = "evict_pre_compare_hit"
        elif (
            handshake
            and inputs.in_valid
            and not hit
            and pre_valid
            and pre_vpn is not None
            and ((pre_vpn >> 3) == cand_high)
        ):
            special_event = "same_edge_repeat"
        elif inputs.in_valid and hit and not handshake:
            special_event = "filter_without_handshake"
        elif (
            inputs.in_valid
            and not hit
            and not flush
            and v_next
            and cand_high in st.flushed_highs
        ):
            special_event = "flush_resend"
            flushed_highs.discard(cand_high)

        next_state = ModelState(
            v=v_next,
            next_req=new_next_req,
            old_reqs=tuple(new_reqs),
            old_valids=tuple(new_valids),
            index=new_index,
            handshake_ordinal=next_ordinal,
            flushed_highs=frozenset(flushed_highs),
        )
        sample_ordinal = next_ordinal if (handshake and not flush) else None
        return CycleExpectation(
            pre_valid=pre_valid,
            pre_vpn=pre_vpn,
            pre_s2xlate=s2xlate,
            handshake=handshake,
            hit=hit,
            candidate=cand,
            candidate_high=cand_high,
            flush=flush,
            flush_source=inputs.flush_source,
            post_valid=v_next,
            post_vpn=post_vpn,
            post_s2xlate=s2xlate,
            next_state=next_state,
            is_reset=False,
            special_event=special_event,
            handshake_ordinal=sample_ordinal,
        )

    def commit(self, next_state):
        self.state = next_state
