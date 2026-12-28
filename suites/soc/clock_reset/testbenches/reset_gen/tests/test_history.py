import pytest
from suites.soc.clock_reset.testbenches.reset_gen.transactions import Levels


@pytest.mark.scenario("S-SELECT")
async def test_select_history(reset_gen_env):
    """翻转非选源后置位选源，按极性表检查隔离与立即高，撤销四沿结束"""
    env = reset_gen_env
    idle = (Levels(), None, None)
    await env.run("SELECT", [
        (Levels(reset=1), "M-01", "M-01"), *[idle]*4,
        (Levels(dft_lgc_rst_n=0), "M-00", "M-00"),
        (Levels(), "M-00", "M-00"),
        (Levels(reset=1), "M-01", "M-01"), *[idle]*4,
        (Levels(dft_mode=1), "M-00", "M-00"),
        (Levels(reset=1, dft_mode=1), "M-00", "M-00"),
        (Levels(dft_mode=1), "M-00", "M-00"),
        (Levels(dft_mode=1, dft_lgc_rst_n=0), "M-01", "M-01"),
        *[(Levels(dft_mode=1), None, None)]*4,
    ])


@pytest.mark.scenario("S-RELEASE")
async def test_release_history(reset_gen_env):
    """撤销两沿再置位，从最后一次置位重新计三沿释放，第四沿确认"""
    env = reset_gen_env
    hold = (Levels(), "M-10", "M-10")
    await env.run("RELEASE", [
        (Levels(reset=1), None, None), hold, hold,
        (Levels(reset=1), "M-12", "M-12"),
        (Levels(), "M-12", "M-12"), hold,
        (Levels(), "M-10", "M-11"),
        (Levels(), "M-11", "M-11"),
    ])


@pytest.mark.scenario("S-SCAN")
async def test_scan_history(reset_gen_env):
    """扫描下切换低有效输入，按反相表检查，退出核对背景并撤销四沿"""
    env = reset_gen_env
    high = Levels(dft_scan_mode=1, dft_lgc_rst_n=0)
    await env.run("SCAN", [
        (Levels(reset=1), None, None),
        (Levels(reset=1, dft_scan_mode=1), "M-21", "M-21"),
        (Levels(dft_scan_mode=1), "M-21", "M-21"),
        *[(high, "M-20", "M-20")]*3,
        (Levels(), "M-22", "M-22"),
        *[(Levels(), None, None)]*3,
    ])
