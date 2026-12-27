"""Functional coverage definitions for ExuBlock transactions.

The bins describe observations that a compliant DUT can reach through legal
stimulus.  They count reachability only; result correctness is checked by the
scenario checker in ``tests``.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


DEFINITIONS: dict[str, CoverGroupDef] = {
    "alu": CoverGroupDef(
        "exublock.alu",
        (
            CoverPointDef(
                "event",
                {
                    "alu": Bin.values("alu"),
                    "alu_sub": Bin.values("alu_sub"),
                    "alu_and": Bin.values("alu_and"),
                    "alu_sll": Bin.values("alu_sll"),
                },
                description=(
                    "[CK-ALU-BASIC=alu, CK-ALU-BASIC=alu_sub, "
                    "CK-ALU-BASIC=alu_and, CK-ALU-BASIC=alu_sll] "
                    "实际观察到整数 ALU 的关键操作结果域"
                ),
            ),
        ),
        description="ExuBlock integer ALU functional coverage",
    ),
    "bju": CoverGroupDef(
        "exublock.bju",
        (
            CoverPointDef(
                "event",
                {
                    "taken": Bin.values("taken"),
                    "mispredict": Bin.values("mispredict"),
                    "bne": Bin.values("bne"),
                    "blt": Bin.values("blt"),
                    "bge": Bin.values("bge"),
                    "bltu": Bin.values("bltu"),
                    "bgeu": Bin.values("bgeu"),
                },
                description=(
                    "[CK-BJU=taken, CK-BJU=mispredict, CK-BJU=bne, CK-BJU=blt, "
                    "CK-BJU=bge, CK-BJU=bltu, CK-BJU=bgeu] "
                    "实际观察到 BJU 比较类型分支与 mispredict 结果域"
                ),
            ),
        ),
        description="ExuBlock branch/jump resolve coverage",
    ),
    "div": CoverGroupDef(
        "exublock.div",
        (
            CoverPointDef(
                "event",
                {
                    "divu": Bin.values("divu"),
                    "div": Bin.values("div"),
                    "rem": Bin.values("rem"),
                    "divw": Bin.values("divw"),
                    "remw": Bin.values("remw"),
                    "divuw": Bin.values("divuw"),
                    "remuw": Bin.values("remuw"),
                },
                description=(
                    "[CK-DIV=divu, CK-DIV=div, CK-DIV=rem, CK-DIV=divw, "
                    "CK-DIV=remw, CK-DIV=divuw, CK-DIV=remuw] "
                    "实际观察到有符号/无符号及字宽除法与余数完成"
                ),
            ),
        ),
        description="ExuBlock divider coverage",
    ),
    "mul": CoverGroupDef(
        "exublock.mul",
        (
            CoverPointDef(
                "event",
                {
                    "alu4": Bin.values("alu4"),
                    "alu5": Bin.values("alu5"),
                    "mulh": Bin.values("mulh"),
                    "mulhsu": Bin.values("mulhsu"),
                    "mulhu": Bin.values("mulhu"),
                    "mulw": Bin.values("mulw"),
                },
                description=(
                    "[CK-MUL=alu4, CK-MUL=alu5, CK-MUL=mulh, CK-MUL=mulhsu, "
                    "CK-MUL=mulhu, CK-MUL=mulw] "
                    "两条乘法通道及高半/字宽乘法结果域均实际完成"
                ),
            ),
        ),
        description="ExuBlock multiply channel coverage",
    ),
    "i2f": CoverGroupDef(
        "exublock.i2f",
        (
            CoverPointDef(
                "event",
                {
                    "zero": Bin.values("zero"),
                    "s32_f16": Bin.values("s32_f16"),
                    "s32_f32": Bin.values("s32_f32"),
                    "s32_f64": Bin.values("s32_f64"),
                    "s64_f64": Bin.values("s64_f64"),
                    "move": Bin.values("move"),
                    "s32_f32_inexact": Bin.values("s32_f32_inexact"),
                    "s64_f64_inexact": Bin.values("s64_f64_inexact"),
                    "s32_f16_overflow": Bin.values("s32_f16_overflow"),
                    "frm_rtz": Bin.values("frm_rtz"),
                },
                description=(
                    "[CK-I2F=zero, CK-I2F=s32_f16, CK-I2F=s32_f32, "
                    "CK-I2F=s32_f64, CK-I2F=s64_f64, CK-I2F=move, "
                    "CK-I2F=s32_f32_inexact, CK-I2F=s64_f64_inexact, "
                    "CK-I2F=s32_f16_overflow, CK-I2F=frm_rtz] "
                    "实际观察到零/非零整数转换、非精确/溢出、合法舍入模式及 move NaN-boxing 路径"
                ),
            ),
        ),
        description="ExuBlock I2F conversion coverage",
    ),
    "bku": CoverGroupDef(
        "exublock.bku",
        (
            CoverPointDef(
                "event",
                {
                    "clz": Bin.values("clz"),
                    "ctz": Bin.values("ctz"),
                    "cpop": Bin.values("cpop"),
                    "clmul": Bin.values("clmul"),
                    "clmulh": Bin.values("clmulh"),
                    "clmulr": Bin.values("clmulr"),
                    "xpermn": Bin.values("xpermn"),
                    "xpermb": Bin.values("xpermb"),
                },
                description=(
                    "[CK-BKU=clz, CK-BKU=ctz, CK-BKU=cpop, CK-BKU=clmul, "
                    "CK-BKU=clmulh, CK-BKU=clmulr, CK-BKU=xpermn, CK-BKU=xpermb] "
                    "实际观察到 BKU 计数、无进位乘法与位/字节置换结果域"
                ),
            ),
        ),
        description="ExuBlock bitmanip coverage",
    ),
    "vset": CoverGroupDef(
        "exublock.vset",
        (
            CoverPointDef(
                "event",
                {
                    "avl_lt": Bin.values("avl_lt"),
                    "avl_eq": Bin.values("avl_eq"),
                    "avl_gt": Bin.values("avl_gt"),
                    "illegal": Bin.values("illegal"),
                    "preserve_default": Bin.values("preserve_default"),
                    "readvl": Bin.values("readvl"),
                    "vsetvli": Bin.values("vsetvli"),
                    "vsetivli": Bin.values("vsetivli"),
                },
                description=(
                    "[CK-VSET-LEGAL=avl_lt, CK-VSET-LEGAL=avl_eq, "
                    "CK-VSET-LEGAL=avl_gt, CK-VSET-LEGAL=illegal, "
                    "CK-VSET-PRESERVE=preserve_default, "
                    "CK-VSET-READVL=readvl, CK-VSET-LEGAL=vsetvli, "
                    "CK-VSET-LEGAL=vsetivli] 实际观察到 VSet 关键结果域"
                ),
            ),
        ),
        description="ExuBlock VSet legal and preserve coverage",
    ),
    "control": CoverGroupDef(
        "exublock.control",
        (
            CoverPointDef(
                "event",
                {
                    "flush_cancel": Bin.values("flush_cancel"),
                    "cross_wakeup": Bin.values("cross_wakeup"),
                    "cross_no_wakeup": Bin.values("cross_no_wakeup"),
                    "f2i_forward": Bin.values("f2i_forward"),
                    "reset_quiet": Bin.values("reset_quiet"),
                    "ready_accept": Bin.values("ready_accept"),
                },
                description=(
                    "[CK-FLUSH=flush_cancel, CK-CROSS=cross_wakeup, "
                    "CK-CROSS=cross_no_wakeup, CK-CROSS=f2i_forward, "
                    "CK-RESET-HANDSHAKE=reset_quiet, "
                    "CK-RESET-HANDSHAKE=ready_accept] "
                    "实际观察到共享取消、跨区与复位握手结果域"
                ),
            ),
        ),
        description="ExuBlock shared control coverage",
    ),
}


def instantiate_groups() -> dict[str, Any]:
    """Create one fresh formal group instance per DUT test."""
    return {
        key: definition.instantiate(f"exublock.{key}")
        for key, definition in DEFINITIONS.items()
    }


def sample_event(
    group: Any,
    event: str,
    *,
    metadata: Mapping[str, Any] | None = None,
) -> None:
    """Sample one observed event on a formal group at its comparison path."""
    group.sample({"event": event}, metadata=metadata)
