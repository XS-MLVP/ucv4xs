from toffee import Bin, CoverGroupDef, CoverPointDef


PMP_DEFINITION = CoverGroupDef(
    "pmp",
    (
        CoverPointDef("event", {"cfg_write": Bin.values("cfg_write"),
                                "addr_write": Bin.values("addr_write"),
                                "lock": Bin.values("lock"),
                                "tor_lock": Bin.values("tor_lock"),
                                "invalid_csr": Bin.values("invalid_csr"),
                                "all_entries": Bin.values("all_entries"),
                                "pma": Bin.values("pma")},
                      description="PMP/PMA 配置写入、地址写入、锁、TOR 锁、非法 CSR 和全 entry 覆盖。"),
        CoverPointDef("mode", {"off": Bin.values("off"), "tor": Bin.values("tor"),
                               "napot": Bin.values("napot")},
                      description="地址匹配模式（PlatformGrain=4KB，NA4 被粗化为 NAPOT，不可单独选择）。"),
        CoverPointDef("table", {"pmp": Bin.values("pmp"), "pma": Bin.values("pma")},
                      description="PMP 与 PMA 两套映射。"),
    ),
    description="PMP/PMA 配置寄存器与地址掩码语义。",
)


class PmpCoverage:
    def __init__(self) -> None:
        self.group = PMP_DEFINITION.instantiate("pmp")

    def sample(self, event: str, mode: str = "off", table: str = "pmp") -> None:
        self.group.sample({"event": event, "mode": mode, "table": table}, details=False)
