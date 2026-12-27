"""Single-owner pin driver for IssueQueueLdu Bundle inputs."""

from suites.backend.int_region.testbenches.iq_ldu.env.bundle import ENQ_BIT_FIELDS, WAKEUP_ALL_FIELD_NAMES, IssueQueueLduBundles
from suites.backend.int_region.testbenches.iq_ldu.transactions import Uop


def _zero_enq() -> dict[str, int]:
    return {"valid": 0, **{name: 0 for name in ENQ_BIT_FIELDS}}


class IssueQueueLduDriver:
    """Drive all public inputs through one explicit owner."""

    def __init__(self, bundles: IssueQueueLduBundles) -> None:
        self.bundles = bundles

    def drive_idle(self) -> None:
        self.bundles.enq0.drive(_zero_enq())
        self.bundles.enq1.drive(_zero_enq())
        self.drive_flush()
        self.drive_responses()
        self.drive_wakeup()
        self.drive_wakeup_all(0)
        self.drive_mem_wakeup()
        self.drive_cancel()

    def set_enq(self, port: int, uop: Uop | None) -> None:
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port: {port}")
        target = self.bundles.enq0 if port == 0 else self.bundles.enq1
        target.drive(uop.to_enq_fields(valid=1) if uop is not None else _zero_enq())

    def drive_flush(
        self,
        *,
        valid: int = 0,
        level: int = 0,
        rob_flag: int = 0,
        rob_value: int = 0,
        rob_is_former: int = 0,
    ) -> None:
        self.bundles.flush.drive(
            {
                "valid": valid,
                "level": level,
                "robIdx_flag": rob_flag,
                "robIdx_value": rob_value & 0xFF,
                "robIdx_isFormer": rob_is_former,
            }
        )

    def drive_responses(
        self,
        *,
        og0_failed: int = 0,
        og0_fuType: int = 0,
        og1_failed: int = 0,
        og1_fuType: int = 0,
        sn_finalSuccess: int = 0,
        sn_lqIdx_flag: int = 0,
        sn_lqIdx_value: int = 0,
    ) -> None:
        self.bundles.responses.drive(
            {
                "og0_failed": og0_failed,
                "og0_fuType": og0_fuType,
                "og1_failed": og1_failed,
                "og1_fuType": og1_fuType,
                "sn_finalSuccess": sn_finalSuccess,
                "sn_lqIdx_flag": sn_lqIdx_flag,
                "sn_lqIdx_value": sn_lqIdx_value & 0x7F,
            }
        )

    def drive_wakeup(
        self,
        *,
        wb1_valid: int = 0,
        wb1_rfWen: int = 0,
        wb1_pdest: int = 0,
        iq0_rfWen: int = 0,
        iq0_pdest: int = 0,
        iq0_loadDependency_0: int = 0,
        iq0_loadDependency_1: int = 0,
        iq0_loadDependency_2: int = 0,
        iq0_is0Lat: int = 0,
        iq0_rcDest: int = 0,
        iqd0_rfWen: int = 0,
        iqd0_pdest: int = 0,
        iqd0_loadDependency_0: int = 0,
        iqd0_loadDependency_1: int = 0,
        iqd0_loadDependency_2: int = 0,
        iqd0_is0Lat: int = 0,
        iqd0_rcDest: int = 0,
    ) -> None:
        self.bundles.wakeup.drive(
            {
                "wb1_valid": wb1_valid,
                "wb1_rfWen": wb1_rfWen,
                "wb1_pdest": wb1_pdest & 0xFF,
                "iq0_rfWen": iq0_rfWen,
                "iq0_pdest": iq0_pdest & 0xFF,
                "iq0_loadDependency_0": iq0_loadDependency_0 & 0x3,
                "iq0_loadDependency_1": iq0_loadDependency_1 & 0x3,
                "iq0_loadDependency_2": iq0_loadDependency_2 & 0x3,
                "iq0_is0Lat": iq0_is0Lat,
                "iq0_rcDest": iq0_rcDest & 0x3F,
                "iqd0_rfWen": iqd0_rfWen,
                "iqd0_pdest": iqd0_pdest & 0xFF,
                "iqd0_loadDependency_0": iqd0_loadDependency_0 & 0x3,
                "iqd0_loadDependency_1": iqd0_loadDependency_1 & 0x3,
                "iqd0_loadDependency_2": iqd0_loadDependency_2 & 0x3,
                "iqd0_is0Lat": iqd0_is0Lat,
                "iqd0_rcDest": iqd0_rcDest & 0x3F,
            }
        )

    def drive_wakeup_all(self, pattern: int) -> None:
        """Drive every legal wakeup input to a full-width 0/1 toggle pattern."""
        value = 1 if pattern else 0
        fields: dict[str, int] = {}
        for name in WAKEUP_ALL_FIELD_NAMES:
            if name.endswith("pdest"):
                fields[name] = 0xFF if value else 0
            elif name.endswith("rcDest"):
                fields[name] = 0x3F if value else 0
            elif "loadDependency" in name:
                fields[name] = 0x3 if value else 0
            else:
                fields[name] = value
        self.bundles.wakeup_all.drive(fields)

    def drive_mem_wakeup(
        self,
        *,
        valid: int = 0,
        rf_wen: int = 0,
        fp_wen: int = 0,
        pdest: int = 0,
    ) -> None:
        self.bundles.mem.drive(
            {
                "load_valid": valid,
                "load_rfWen": rf_wen,
                "load_fpWen": fp_wen,
                "load_pdest": pdest & 0xFF,
            }
        )

    def drive_cancel(
        self,
        *,
        og0: tuple[int, int, int, int, int, int] = (0, 0, 0, 0, 0, 0),
        ld: tuple[int, int, int] = (0, 0, 0),
        replace_rc_idx: int = 0,
    ) -> None:
        self.bundles.cancel.drive(
            {
                "og0_0": og0[0],
                "og0_2": og0[1],
                "og0_4": og0[2],
                "og0_6": og0[3],
                "og0_7": og0[4],
                "og0_8": og0[5],
                "ld_0": ld[0],
                "ld_1": ld[1],
                "ld_2": ld[2],
                "replaceRCIdx": replace_rc_idx & 0x3F,
            }
        )
