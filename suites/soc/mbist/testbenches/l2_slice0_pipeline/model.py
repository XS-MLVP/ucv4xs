"""Input-history characterization of the public-292ba8ef6 / DefaultConfig leaf.

The design and verification specs trace P-SELECT, P-PAYLOAD, P-ACK, P-RETURN
and P-RESET to the supplied same-source behavior description. Use the fixed
two-state port domain and the stable W/E-/E+ schedule in those specs.
"""

from collections.abc import Mapping

from .transactions import Command, Payload, Phase


# Decode the full parent array number before projecting child field widths.
_ARRAY_TARGET = dict.fromkeys(range(0x11, 0x1B), 0) | dict.fromkeys(range(0x1B, 0x23), 1)
_TARGET_WIDTHS = ((5, 10, 8, 148), (6, 13, 1, 137))


def _low(value: int, width: int) -> int:
    return value % (2 ** width)


class LeafModel:
    """Keep the last command, shared payload, sampled request and local read word."""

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

            if active:
                old_target = _ARRAY_TARGET.get(self._command.array)
                self._word = 0 if old_target is None else inputs[f"toNextPipeline_{old_target}_outdata"]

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
                        array=inputs["mbist_array"], broadcast=broadcast,
                        write_enable=write_enable, read_enable=read_enable,
                        payload=self._payload,
                    )

        result = {
            "mbist_ack": self._request * max(
                inputs["toNextPipeline_0_ack"], inputs["toNextPipeline_1_ack"]
            ),
        }
        if self._word is not None:
            result["mbist_outdata"] = self._word

        target = _ARRAY_TARGET.get(self._command.array)
        for route, (array_bits, address_bits, be_bits, word_bits) in enumerate(_TARGET_WIDTHS):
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
            result.update((prefix + field, value if enabled else 0) for field, value in gated.items())
        return result
