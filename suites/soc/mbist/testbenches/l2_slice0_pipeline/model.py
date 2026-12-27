"""DUT-free input-history model for public-9b0eeb0a5 L2Slice.

This is an inferred characterization for the fixed ``DefaultConfig`` leaf
interface.  It is not a confirmed product contract.  Expected values are built
only from the immutable input frame and prior input history; the model never
imports the DUT or reads actual outputs to construct an answer.

All state and comparisons use unsigned bit maps whose units are bits.  The
full six-bit parent array code is retained as command identity and decoded
before each child projection.  The input ledger contains the sampled command
(four command fields), shared payload (four fields), sampled request level and
a predicted local read word.  Before the first active edge that word has no
established value and is omitted from the prediction.
"""

from collections.abc import Mapping

from .transactions import Command, Payload, Phase


# Decode the complete parent array code before projecting child widths.  The
# explicit table mirrors the documented interval split rather than a narrowed
# child field.
_ARRAY_TARGET = dict.fromkeys(range(0x11, 0x1B), 0) | dict.fromkeys(
    range(0x1B, 0x23), 1
)
_TARGET_WIDTHS = ((5, 10, 8, 148), (6, 13, 1, 137))


def _low(value: int, width: int) -> int:
    return value % (2 ** width)


class LeafModel:
    """Update the input ledger and project all applicable leaf outputs.

    ``WINDOW(reset=1)`` clears the nine command/payload/request state levels
    without clearing the read word.  ``BEFORE_EDGE`` is read-only.  ``EDGE``
    first predicts the read word from the pre-edge command array and current
    activity, then updates non-reset request and command history.  ACK remains
    a live combination of the sampled request and current child ACK levels.
    """

    def __init__(self):
        # Bootstrap establishes the command domain with an idle reset.
        self._command = Command()
        self._payload = Payload()
        self._request = 0
        self._word: int | None = None

    def predict(self, phase: Phase, inputs: Mapping[str, int]) -> dict[str, int]:
        """Evaluate one input frame after the checker verifies its pin levels.

        Reset transitions are observed in W. E- leaves history intact. E+
        samples against that history before advancing the command domain.
        """
        reset = inputs["reset"]
        if phase is Phase.WINDOW and reset:
            self._command = Command()
            self._payload = Payload()
            self._request = 0

        if phase is Phase.EDGE:
            incoming_target = _ARRAY_TARGET.get(inputs["mbist_array"])
            broadcast = inputs["mbist_all"]
            request = inputs["mbist_req"]
            active = bool(broadcast or (request and incoming_target is not None))

            # The read word selects from the old command array.  An empty old
            # selection writes zero; an active edge without reset still
            # updates the word even when reset is asserted.
            if active:
                old_target = _ARRAY_TARGET.get(self._command.array)
                self._word = (
                    0
                    if old_target is None
                    else inputs[f"toNextPipeline_{old_target}_outdata"]
                )

            if not reset:
                self._request = request
                if active:
                    write_enable = inputs["mbist_writeen"]
                    read_enable = inputs["mbist_readen"]
                    if write_enable or read_enable:
                        self._payload = Payload(
                            write_address=inputs["mbist_addr"],
                            read_address=inputs["mbist_addr_rd"],
                            byte_enable=inputs["mbist_be"],
                            write_data=inputs["mbist_indata"],
                        )
                    self._command = Command(
                        array=inputs["mbist_array"],
                        broadcast=broadcast,
                        write_enable=write_enable,
                        read_enable=read_enable,
                        payload=self._payload,
                    )

        result = {
            "mbist_ack": self._request
            * max(
                inputs["toNextPipeline_0_ack"],
                inputs["toNextPipeline_1_ack"],
            ),
        }
        if self._word is not None:
            result["mbist_outdata"] = self._word

        target = _ARRAY_TARGET.get(self._command.array)
        for route, (array_bits, address_bits, be_bits, word_bits) in enumerate(
            _TARGET_WIDTHS
        ):
            prefix = f"toNextPipeline_{route}_"
            enabled = bool(self._command.broadcast or target == route)
            common = {
                "req": self._request,
                "be": _low(self._payload.byte_enable, be_bits),
                "indata": _low(self._payload.write_data, word_bits),
            }
            gated = {
                "array": _low(self._command.array, array_bits),
                "all": self._command.broadcast,
                "writeen": self._command.write_enable,
                "readen": self._command.read_enable,
                "addr": _low(self._payload.write_address, address_bits),
                "addr_rd": _low(self._payload.read_address, address_bits),
            }
            result.update((prefix + field, value) for field, value in common.items())
            result.update(
                (prefix + field, value if enabled else 0)
                for field, value in gated.items()
            )
        return result


__all__ = ["LeafModel"]
