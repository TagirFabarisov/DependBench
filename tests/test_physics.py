import pytest

from riskcps.core import Simulation
from riskcps.physics import MethaneZone, MethaneZoneType, Sump, SumpType


class FakePump:
    def __init__(self, q):
        self.q = q

    def outflow(self, dt):
        return self.q, frozenset({"pumpfault"} if self.q else ())


def run_sump(pump_q=0.0, steps=100):
    sim = Simulation(seed=1)
    sump = Sump(sim, "sump", SumpType(area=10.0, inflow_mean=0.01, inflow_std=0.0, surge_rate=0.0, initial_level=1.0, initial_level_std=0.0), dt=1.0)
    sump.add_pump(FakePump(pump_q))
    for _ in range(steps):
        sump.step()
    return sump, sim.trace


def test_level_rises_linearly_with_constant_inflow_and_no_pump():
    sump, _ = run_sump()
    assert sump.level == pytest.approx(1.0 + 0.01 * 100 / 10.0)


def test_pump_drains_and_its_tags_reach_the_level_record():
    sump, trace = run_sump(pump_q=0.03)
    assert sump.level == pytest.approx(1.0 + (0.01 - 0.03) * 100 / 10.0)
    assert all("pumpfault" in r.tags for r in trace.select("sump", "level"))


def test_sump_cannot_go_below_empty():
    sump, _ = run_sump(pump_q=1.0, steps=50)
    assert sump.level == 0.0


def test_methane_settles_at_release_over_ventilation_without_bursts():
    sim = Simulation(seed=1)
    z = MethaneZone(sim, "methane", MethaneZoneType(baseline_release=0.003, ventilation=0.003, burst_rate=0.0, initial=0.0, initial_std=0.0), dt=1.0)
    for _ in range(5000):
        z.step()
    assert z.concentration == pytest.approx(1.0, abs=1e-3)
