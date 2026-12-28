from toffee import Bin, CoverGroupDef, CoverPointDef


BYTE = CoverGroupDef("FC-OFFSET", points=(
    CoverPointDef("slot", bins={
        f"width{width}_byte{byte}": Bin.values(width * 16 + byte)
        for width in (1, 2, 4, 8) for byte in range(0, 16, width)
    }),
    CoverPointDef("wrap", bins={f"width{w}": Bin.values(w) for w in (1, 2, 4, 8)}),
), description="CK-BYTE 实测宽度与字节位置，首个回绕索引的实测激励")

PROBE = CoverGroupDef("FC-MASK", points=(
    CoverPointDef("mask", bins={f"mask{m}": Bin.values(m)
                                 for m in range(16) if m.bit_count() != 1}),
), description="CK-PROBE 端口压力实测编码，不推定许可")


class Coverage:
    def __init__(self):
        self.byte = BYTE.instantiate("offset")
        self.probe = PROBE.instantiate("pressure")

    def observe(self, mask, index, offset):
        if mask.bit_count() == 1:
            self.byte.sample(dict(slot=16 * mask + offset,
                                  wrap=mask if index == 16 // mask else 0))
        else:
            self.probe.sample(dict(mask=mask))
