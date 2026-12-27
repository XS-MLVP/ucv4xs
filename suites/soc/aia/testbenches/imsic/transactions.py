"""Transaction-level helpers for the IMSIC register, claim and MSI ports."""

EIDELIVERY = 0x70
EITHRESHOLD = 0x72
EIP_WORDS = (0x80, 0x82, 0x84, 0x86)
EIE_WORDS = (0xC0, 0xC2, 0xC4, 0xC6)


def identities_to_words(identities):
    """Pack interrupt identities 1..255 into four little-endian 64-bit words."""
    words = [0, 0, 0, 0]
    for identity in identities:
        if type(identity) is not int or not 1 <= identity <= 255:
            raise ValueError(f"implemented interrupt identity out of range: {identity}")
        words[identity // 64] |= 1 << (identity % 64)
    return words


class InterruptFile:
    """Register and claim API for one M, S or virtual-supervisor file."""

    def __init__(self, env, mode, guest=0):
        if mode not in ("m", "s", "vs"):
            raise ValueError(f"unsupported interrupt-file mode: {mode}")
        if mode == "vs" and not 1 <= guest <= 7:
            raise ValueError(f"virtual-supervisor guest out of range: {guest}")
        self.env = env
        self.mode = mode
        self.guest = guest
        if mode == "m":
            self.priv, self.virt, self.file_index = 3, 0, 0
        elif mode == "s":
            self.priv, self.virt, self.file_index = 1, 0, 1
        else:
            self.priv, self.virt, self.file_index = 1, 1, guest + 1

    def _access_kwargs(self):
        return dict(priv=self.priv, virt=self.virt, guest=self.guest)

    def read(self, selector):
        return self.env.csr_read(selector, **self._access_kwargs())

    def write(self, selector, data, operation=1):
        return self.env.csr_write(
            selector,
            data,
            operation=operation,
            **self._access_kwargs(),
        )

    def set_bits(self, selector, mask):
        return self.write(selector, mask, operation=2)

    def clear_bits(self, selector, mask):
        return self.write(selector, mask, operation=3)

    def write_words(self, addresses, values):
        for address, value in zip(addresses, values):
            self.write(address, value)

    def read_words(self, addresses):
        return [self.read(address) for address in addresses]

    def configure(self, enabled_words, pending_words, *, threshold=0, delivery=1):
        self.write(EIDELIVERY, delivery)
        self.write(EITHRESHOLD, threshold)
        self.write_words(EIE_WORDS, enabled_words)
        self.write_words(EIP_WORDS, pending_words)

    def top(self):
        sample = self.env.select_context(self.priv, self.virt, self.guest)
        key = {"m": "mtopei", "s": "stopei", "vs": "vstopei"}[self.mode]
        return sample[key].as_int()

    def pending_bit(self, sample):
        return (sample["pending"].as_int() >> self.file_index) & 1

    def claim(self):
        before, accepted, after = self.env.claim_top(self.mode, guest=self.guest)
        return before, accepted, after


class MsiSource:
    """Bound MSI request source; payload is the interface's 12-bit encoding."""

    def __init__(self, env):
        self.env = env

    def send(self, file_index, identity):
        return self.env.msi_send(file_index, identity)


class MachineFile(InterruptFile):
    """Compatibility name for the machine-level indirect CSR file."""

    def __init__(self, env):
        super().__init__(env, "m")

    def configure(self, enabled, pending):
        super().configure(identities_to_words(enabled), identities_to_words(pending))

    def top(self):
        return self.env.settled_priority()
