from fiblock import Campaign, ConstantTime, Delay, Deterministic, FaultInjector, PacketLoss

from riskcps.communication import DirectLink, DirectLinkType
from riskcps.control import OFF, ON, PumpController, PumpControllerType
from riskcps.core import Message, Simulation


class Receiver:
    def __init__(self):
        self.got = []

    def receive(self, m):
        self.got.append(m)


def test_direct_link_delivers_after_latency_in_order():
    sim = Simulation(seed=1)
    rx = Receiver()
    link = DirectLink(sim, "l", DirectLinkType(latency=0.5), rx)
    sim.scheduler.at(1.0, lambda: link.send(Message("reading", "s", 1, 1.0)))
    sim.scheduler.at(1.2, lambda: link.send(Message("reading", "s", 2, 1.2)))
    sim.run(1.4)
    assert [m.payload for m in rx.got] == []
    sim.run(2.0)
    assert [m.payload for m in rx.got] == [1, 2]


def test_link_faults_drop_or_delay_messages_and_tag_them():
    sim = Simulation(seed=1)
    rx = Receiver()
    link = DirectLink(sim, "l", DirectLinkType(latency=0.0), rx)
    camp = Campaign({"l": [FaultInjector(PacketLoss(), Deterministic(1.0), ConstantTime(1.0), name="loss"),
                           FaultInjector(Delay(2.0), Deterministic(5.0), ConstantTime(10.0), name="late")]}, seed=1)
    sim.attach_injector(camp)
    for t in [0.5, 1.5, 3.0, 5.0, 6.0, 7.0, 8.0]:
        sim.scheduler.at(t, (lambda tt: (lambda: link.send(Message("reading", "s", tt, tt))))(t))
    sim.run(9.0)
    dropped = sim.trace.select("l", "dropped")
    # one packet lost at 1.5; under the delay fault nothing arrives until the first late reading is due (5.0, 6.0)
    assert [(r.t, set(r.tags)) for r in dropped] == [(1.5, {"loss"}), (5.0, {"late"}), (6.0, {"late"})]
    delivered = [(m.payload, m.tags) for m in rx.got]
    assert delivered[:2] == [(0.5, frozenset()), (3.0, frozenset())]
    late = [p for p, tags in delivered if "late" in tags]
    assert late == [5.0, 6.0], "then the readings sent at 5.0 and 6.0 arrive two seconds late, in order, tagged"


def controller_with(water, methane, sim=None):
    sim = sim or Simulation(seed=1)
    rx = Receiver()
    c = PumpController(sim, "controller", PumpControllerType(), link=DirectLink(sim, "cmd", DirectLinkType(0.0), rx))
    c.receive(Message("water_level", "ws", water, 0.0, frozenset({"w"})))
    c.receive(Message("methane", "ms", methane, 0.0, frozenset({"m"})))
    return c, rx, sim


def test_controller_hysteresis_and_methane_inhibition():
    c, rx, sim = controller_with(2.5, 0.5)
    c.decide()
    assert c.demand and not c.inhibited and rx.got == [] 
    sim.run(0.0)
    assert rx.got[-1].payload == ON and rx.got[-1].tags == {"w", "m"}, "the command carries the tags of both readings"
    c.receive(Message("water_level", "ws", 1.5, 0.0)); c.decide()
    assert c.demand, "between low and high the previous decision holds"
    c.receive(Message("methane", "ms", 0.9, 0.0)); c.decide(); sim.run(0.0)
    assert c.inhibited and rx.got[-1].payload == OFF
    c.receive(Message("methane", "ms", 0.7, 0.0)); c.decide()
    assert c.inhibited, "stays inhibited until methane falls to the release level"
    c.receive(Message("methane", "ms", 0.6, 0.0)); c.decide(); sim.run(0.0)
    assert not c.inhibited and rx.got[-1].payload == ON
    c.receive(Message("water_level", "ws", 0.9, 0.0)); c.decide(); sim.run(0.0)
    assert not c.demand and rx.got[-1].payload == OFF
