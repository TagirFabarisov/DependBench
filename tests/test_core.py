from riskcps.core import MISSING, InjectionHooks, Simulation, Trace


class FakeInjector:
    """Minimal stand-in for a fault injector: doubles values at one point."""
    def __init__(self):
        self.advanced = []

    def advance(self, t):
        self.advanced.append(t)

    def inject(self, point, value):
        class Out:
            pass
        o = Out()
        if point == "x":
            o.value, o.missing, o.caused_by = value * 2, False, ("double",)
        elif point == "drop":
            o.value, o.missing, o.caused_by = None, True, ("loss",)
        else:
            o.value, o.missing, o.caused_by = value, False, ()
        return o


def test_hooks_pass_through_without_injector_and_tag_with_one():
    h = InjectionHooks()
    h.declare("x")
    assert h.apply("x", 3).value == 3 and h.apply("x", 3).tags == frozenset()
    inj = FakeInjector()
    h.attach(inj)
    out = h.apply("x", 3)
    assert out.value == 6 and out.tags == {"double"} and not out.missing
    gone = h.apply("drop", 1)
    assert gone.missing and gone.value is MISSING and gone.tags == {"loss"}
    assert h.points() == ["x"]


def test_simulation_advances_injector_with_the_clock_and_streams_are_independent():
    sim = Simulation(seed=3)
    inj = FakeInjector()
    sim.attach_injector(inj)
    sim.scheduler.at(1.0, lambda: None)
    sim.scheduler.at(2.5, lambda: None)
    sim.run(4.0)
    assert inj.advanced == [1.0, 2.5, 4.0]
    a = sim.rng("a").random(); b = Simulation(seed=3).rng("a").random()
    assert a == b, "same seed and stream name give the same draw"
    assert sim.rng("b").random() != Simulation(seed=3).rng("a").random()


def test_trace_queries():
    tr = Trace()
    tr.record(0.0, "s", "physical", "level", 1.0)
    tr.record(1.0, "s", "physical", "level", 1.1, {"f"})
    tr.record(1.0, "p", "actuation", "on", True, {"f"})
    assert tr.series("s", "level") == [(0.0, 1.0), (1.0, 1.1)]
    assert [r.component for r in tr.select(tagged="f")] == ["s", "p"]
    assert list(tr.first_tagged("f")) == ["s", "p"] and tr.components() == ["s", "p"]
