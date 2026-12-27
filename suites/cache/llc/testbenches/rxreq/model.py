"""Expected RXREQ leaf relations derived from offered traffic and edge history."""

from .transactions import RequestPayload


def chi_identity(payload: RequestPayload) -> dict[str, int]:
    """Project the full unsigned 11/11/12-bit identity from the frozen source payload.

    For public-292ba8ef6 / DefaultConfig, inputs/docs/rxreq-chi-identity.md
    lines 7–14 require same-request preservation of TgtID, SrcID and the
    applicable external TxnID. The checker ties the source UID to the
    reset-low edge on which both interfaces accept and owns qualification.
    The projection is stateless and independent of sampled or replayed task
    values, the test UID, local reqID, and parent response or reuse history.
    """
    return {"tgtID": payload.tgtID, "srcID": payload.srcID, "txnID": payload.txnID}


def task_fields(payload: RequestPayload, preceding_accepts: int) -> dict[str, int]:
    """Candidate structural relations from CK-ADDRESS, CK-PAYLOAD and CK-ID.

    Decompose the 48-bit byte address into a byte offset within a 64-byte
    line, a line's bank, a set index and a tag. The local reqID uses the bank
    and the number of prior ordinary accepts in this leaf's reset window.
    These inferred relations describe the leaf through the buffer input.
    """
    upper, off = divmod(payload.addr, 64)
    upper, bank = divmod(upper, 4)
    tag, set_index = divmod(upper, 8192)
    values = payload.values()
    del values["addr"]
    values["chiOpcode"] = values.pop("opcode")
    return {
        **values, "tag": tag, "set": set_index, "bank": bank, "off": off,
        "reqID": bank * 512 + preceding_accepts % 512,
    }
