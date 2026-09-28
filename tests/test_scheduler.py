from riskcps.core import Scheduler


def test_events_run_in_time_then_insertion_order():
    s = Scheduler()
    seen = []
    s.at(2.0, lambda: seen.append("b"))
    s.at(1.0, lambda: seen.append("a"))
    s.at(2.0, lambda: seen.append("c"))
    s.run(until=5.0)
    assert seen == ["a", "b", "c"] and s.t == 5.0


def test_every_repeats_and_listener_sees_each_new_time():
    s = Scheduler()
    ticks, times = [], []
    s.on_time_advance(times.append)
    s.every(1.0, lambda: ticks.append(s.t), start=1.0)
    s.run(until=3.0)
    assert ticks == [1.0, 2.0, 3.0] and times == [1.0, 2.0, 3.0]


def test_never_schedules_in_the_past_and_cancel_works():
    s = Scheduler()
    s.run(until=5.0)
    seen = []
    h = s.at(1.0, lambda: seen.append("late"))     # clamped to now
    s.cancel(h)
    s.at(6.0, lambda: seen.append("ok"))
    s.run(until=10.0)
    assert seen == ["ok"]
