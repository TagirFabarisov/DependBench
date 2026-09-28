from fiblock import Campaign, ConstantTime, Delay, Deterministic, FaultInjector, PacketLoss

from riskcps.communication import DirectLink, DirectLinkType
from riskcps.control import (METHANE_HIGH_STOPPED, OFF, ON, READY, RUNNING, STOPPED, WATER_LOW_STOPPED, PumpController,
                             PumpControllerType)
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


def test_controller_state_machine_hysteresis_and_methane_inhibition():
    c, rx, sim = controller_with(2.5, 0.5)
    assert c.state == STOPPED
    c.decide(); assert c.state == READY, "online: Stopped -> Ready"
    c.decide(); sim.run(0.0)
    assert c.state == RUNNING and rx.got[-1].payload == ON and rx.got[-1].tags == {"w", "m"}, "the command carries the tags of both readings"
    c.receive(Message("water_level", "ws", 1.5, 0.0)); c.decide()
    assert c.state == RUNNING, "between low and high the pump keeps running"
    c.receive(Message("methane", "ms", 0.9, 0.0)); c.decide(); sim.run(0.0)
    assert c.state == METHANE_HIGH_STOPPED and rx.got[-1].payload == OFF
    c.receive(Message("methane", "ms", 0.7, 0.0)); c.decide()
    assert c.state == METHANE_HIGH_STOPPED, "stays inhibited until methane falls to the release level"
    c.receive(Message("methane", "ms", 0.6, 0.0)); c.receive(Message("water_level", "ws", 2.5, 0.0)); c.decide()
    assert c.state == READY, "methane released: back to Ready"
    c.decide(); sim.run(0.0)
    assert c.state == RUNNING and rx.got[-1].payload == ON
    c.receive(Message("water_level", "ws", 0.9, 0.0)); c.decide(); sim.run(0.0)
    assert c.state == WATER_LOW_STOPPED and rx.got[-1].payload == OFF
    c.receive(Message("water_level", "ws", 1.5, 0.0)); c.decide()
    assert c.state == WATER_LOW_STOPPED, "waits for the water to reach the high level again"
    c.receive(Message("water_level", "ws", 2.1, 0.0)); c.decide(); sim.run(0.0)
    assert c.state == RUNNING and rx.got[-1].payload == ON
    c.online = False; c.decide(); sim.run(0.0)
    assert c.state == STOPPED and rx.got[-1].payload == OFF


def test_stuck_watchdog_raises_after_a_long_stay_in_one_state():
    sim = Simulation(seed=1)
    c = PumpController(sim, "controller", PumpControllerType(period=5.0, stuck_after=100.0))
    c.receive(Message("water_level", "ws", 1.5, 0.0)); c.receive(Message("methane", "ms", 0.5, 0.0))
    sim.run(120.0)
    stuck = sim.trace.series("controller", "stuck")
    assert stuck[-1][1] is True and all(v is False for t, v in stuck if t <= 100.0)
    assert set(v for _, v in sim.trace.series("controller", "state")) == {READY}
