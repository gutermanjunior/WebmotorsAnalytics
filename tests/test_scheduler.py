from webmotors_analytics.scheduler import wait_for_next_slot


def test_scheduler_waits_until_deadline():
    clock = {"now": 10.0}
    sleeps = []

    def monotonic():
        return clock["now"]

    def sleep(seconds):
        sleeps.append(seconds)
        clock["now"] += seconds

    next_deadline = wait_for_next_slot(
        15.0,
        10.0,
        monotonic=monotonic,
        sleep=sleep,
    )

    assert sleeps == [5.0]
    assert next_deadline == 25.0


def test_scheduler_skips_missed_slots_without_burst():
    clock = {"now": 37.0}

    next_deadline = wait_for_next_slot(
        10.0,
        10.0,
        monotonic=lambda: clock["now"],
        sleep=lambda _: None,
    )

    assert next_deadline == 40.0


def test_refresh_time_is_absorbed_by_interval():
    clock = {"now": 0.0}
    sleeps = []

    def monotonic():
        return clock["now"]

    def sleep(seconds):
        sleeps.append(seconds)
        clock["now"] += seconds

    # Consulta inicia em t=0; extração + refresh consomem 18 s.
    clock["now"] = 18.0
    next_deadline = wait_for_next_slot(
        60.0,
        60.0,
        monotonic=monotonic,
        sleep=sleep,
    )

    assert sleeps == [42.0]
    assert clock["now"] == 60.0
    assert next_deadline == 120.0
