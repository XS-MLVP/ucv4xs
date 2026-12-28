import pytest

from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import Vector, WIDTHS


@pytest.mark.scenario("S-CMD")
@pytest.mark.scenario("S-DATA")
@pytest.mark.scenario("S-RETURN")
async def test_cmd(mbist_intf_frontend_env):
    """Sweep control pairs and array bits. Compare input identity once per settle."""
    env = mbist_intf_frontend_env
    frames = [Vector()]
    for bits in range(32):
        frames.append(Vector(array=(bits * 37) % 256, all=bits & 1,
                             req=bits >> 1 & 1, ack=bits >> 2 & 1,
                             writeen=bits >> 3 & 1, readen=bits >> 4))
    frames.extend(Vector(array=1 << i) for i in range(8))
    frames.extend([Vector(array=255), Vector()])
    await env.exercise(frames)


@pytest.mark.scenario("S-CMD")
@pytest.mark.scenario("S-DATA")
@pytest.mark.scenario("S-RETURN")
async def test_data(mbist_intf_frontend_env):
    """Walk full mask, payload and opposing addresses. Compare input identity once per settle."""
    env = mbist_intf_frontend_env
    frames = [Vector(), Vector(**{k: (1 << w) - 1 for k, w in WIDTHS.items()})]
    for key in ("be", "addr", "addr_rd", "indata"):
        mask = (1 << WIDTHS[key]) - 1
        for i in range(WIDTHS[key]):
            for value in (1 << i, mask ^ (1 << i)):
                values = {key: value}
                if key in ("addr", "addr_rd"):
                    values["addr_rd" if key == "addr" else "addr"] = value ^ mask
                frames.append(Vector(req=1, writeen=1, **values))
    await env.exercise(frames)


@pytest.mark.scenario("S-CMD")
@pytest.mark.scenario("S-DATA")
@pytest.mark.scenario("S-RETURN")
async def test_return(mbist_intf_frontend_env):
    """Vary ack and returned bits against write data. Compare input identity once per settle."""
    env = mbist_intf_frontend_env
    mask = (1 << 192) - 1
    frames = [Vector()]
    for i in range(192):
        for word in (1 << i, mask ^ (1 << i)):
            frames.append(Vector(req=1, readen=1, ack=i & 1,
                                 outdata=word, indata=word ^ mask))
    frames.extend([Vector(ack=1, outdata=mask), Vector()])
    await env.exercise(frames)
