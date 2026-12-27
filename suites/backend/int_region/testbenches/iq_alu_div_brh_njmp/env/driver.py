"""Single-owner physical driver for IssueQueueAluDivBrhNjmp inputs."""

from .bundle import ENQ_IDLE


class IssueQueueDriver:
    """Drive only DUT inputs; never reads outputs to invent expected values."""

    def __init__(self, bundles):
        self.bundles = bundles
        input_bundles = (
            bundles.enq[0],
            bundles.enq[1],
            bundles.flush,
            bundles.responses,
            bundles.wakeup_from_wb,
            bundles.wakeup_from_wb_delayed,
            *bundles.wakeup_from_iq,
            *bundles.wakeup_from_iq_delayed,
            bundles.wakeup_from_exu,
            bundles.cancels,
        )
        for bundle in input_bundles:
            for pin in bundle.values():
                pin.AsImmWrite()

    def idle_controls(self):
        self.bundles.flush.drive(
            {
                "valid": 0,
                "level": 0,
                "robIdx_flag": 0,
                "robIdx_value": 0,
                "robIdx_isFormer": 0,
            }
        )
        self.bundles.responses.drive(
            {
                "og0_0_failed": 0,
                "og0_1_failed": 0,
                "og1_0_failed": 0,
                "og1_0_finalSuccess": 0,
                "og1_1_finalSuccess": 0,
            }
        )
        self.bundles.wakeup_from_wb.drive({"valid": 0, "rfWen": 0, "pdest": 0})
        self.bundles.wakeup_from_wb_delayed.drive(
            {"valid": 0, "rfWen": 0, "pdest": 0}
        )
        self.bundles.wakeup_from_exu.drive({"valid": 0, "rfWen": 0, "pdest": 0})
        self.clear_iq_wakeups()
        self.clear_iq_delayed_wakeups()
        self.clear_cancels()

    def _clear_iq_bundle_group(self, group):
        for bundle in group:
            idle = {"rfWen": 0, "pdest": 0, "rcDest": 0}
            if "is0Lat" in bundle:
                idle.update(
                    {
                        "is0Lat": 0,
                        "loadDependency_0": 0,
                        "loadDependency_1": 0,
                        "loadDependency_2": 0,
                    }
                )
            bundle.drive(idle)

    def clear_iq_wakeups(self):
        self._clear_iq_bundle_group(self.bundles.wakeup_from_iq)

    def clear_iq_delayed_wakeups(self):
        self._clear_iq_bundle_group(self.bundles.wakeup_from_iq_delayed)

    def clear_cancels(self):
        self.bundles.cancels.drive(
            {
                **{f"og0Cancel_{idx}": 0 for idx in (0, 2, 4, 6, 7, 8)},
                **{f"ldCancel_{idx}": 0 for idx in range(3)},
                "replaceRCIdx_0": 0,
            }
        )

    def clear_enq(self, channel):
        self.bundles.enq[channel].drive(ENQ_IDLE)

    def drive_enq(self, channel, uop, valid=1):
        self.bundles.enq[channel].drive(uop.drive_dict(valid=valid))

    def drive_flush(self, level=0, rob=0, rob_flag=0, is_former=0):
        self.bundles.flush.drive(
            {
                "valid": 1,
                "level": level,
                "robIdx_flag": rob_flag,
                "robIdx_value": rob,
                "robIdx_isFormer": is_former,
            }
        )

    def clear_flush(self):
        self.bundles.flush.drive(
            {
                "valid": 0,
                "level": 0,
                "robIdx_flag": 0,
                "robIdx_value": 0,
                "robIdx_isFormer": 0,
            }
        )

    def drive_responses(
        self,
        *,
        og0_0_failed=0,
        og0_1_failed=0,
        og1_0_failed=0,
        og1_0_finalSuccess=0,
        og1_1_finalSuccess=0,
    ):
        self.bundles.responses.drive(
            {
                "og0_0_failed": og0_0_failed,
                "og0_1_failed": og0_1_failed,
                "og1_0_failed": og1_0_failed,
                "og1_0_finalSuccess": og1_0_finalSuccess,
                "og1_1_finalSuccess": og1_1_finalSuccess,
            }
        )

    def clear_responses(self):
        self.drive_responses()

    def drive_wb_wakeup(self, pdest, rf_wen=1):
        self.bundles.wakeup_from_wb.drive(
            {"valid": 1, "rfWen": rf_wen, "pdest": pdest}
        )

    def clear_wb_wakeup(self):
        self.bundles.wakeup_from_wb.drive({"valid": 0, "rfWen": 0, "pdest": 0})

    def drive_wb_wakeup_delayed(self, pdest, rf_wen=1):
        self.bundles.wakeup_from_wb_delayed.drive(
            {"valid": 1, "rfWen": rf_wen, "pdest": pdest}
        )

    def clear_wb_wakeup_delayed(self):
        self.bundles.wakeup_from_wb_delayed.drive(
            {"valid": 0, "rfWen": 0, "pdest": 0}
        )

    def drive_exu_wakeup(self, pdest, rf_wen=1):
        self.bundles.wakeup_from_exu.drive(
            {"valid": 1, "rfWen": rf_wen, "pdest": pdest}
        )

    def clear_exu_wakeup(self):
        self.bundles.wakeup_from_exu.drive(
            {"valid": 0, "rfWen": 0, "pdest": 0}
        )

    def _drive_iq_wakeup_group(
        self,
        group,
        source,
        pdest,
        rf_wen,
        rc_dest,
        load_dependencies,
        is0_lat,
    ):
        bundle = group[source]
        value = {"rfWen": rf_wen, "pdest": pdest, "rcDest": rc_dest}
        if "is0Lat" in bundle:
            value.update(
                {
                    "is0Lat": is0_lat,
                    "loadDependency_0": load_dependencies[0],
                    "loadDependency_1": load_dependencies[1],
                    "loadDependency_2": load_dependencies[2],
                }
            )
        bundle.drive(value)

    def drive_iq_wakeup(
        self,
        source,
        pdest,
        *,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=0,
    ):
        self._drive_iq_wakeup_group(
            self.bundles.wakeup_from_iq,
            source,
            pdest,
            rf_wen,
            rc_dest,
            load_dependencies,
            is0_lat,
        )

    def drive_iq_wakeup_delayed(
        self,
        source,
        pdest,
        *,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=0,
    ):
        self._drive_iq_wakeup_group(
            self.bundles.wakeup_from_iq_delayed,
            source,
            pdest,
            rf_wen,
            rc_dest,
            load_dependencies,
            is0_lat,
        )

    def drive_og0_cancel(self, exu):
        values = {f"og0Cancel_{idx}": int(idx == exu) for idx in (0, 2, 4, 6, 7, 8)}
        values.update({f"ldCancel_{idx}": 0 for idx in range(3)})
        values["replaceRCIdx_0"] = 0
        self.bundles.cancels.drive(values)

    def drive_load_cancel(self, lane):
        values = {f"og0Cancel_{idx}": 0 for idx in (0, 2, 4, 6, 7, 8)}
        values.update({f"ldCancel_{idx}": int(idx == lane) for idx in range(3)})
        values["replaceRCIdx_0"] = 0
        self.bundles.cancels.drive(values)

    def drive_replace_rc_idx(self, value):
        self.bundles.cancels.drive(
            {
                **{f"og0Cancel_{idx}": 0 for idx in (0, 2, 4, 6, 7, 8)},
                **{f"ldCancel_{idx}": 0 for idx in range(3)},
                "replaceRCIdx_0": value,
            }
        )
