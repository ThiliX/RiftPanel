from datetime import date

from riftpanel.core.domain.stats import pages_turned, reading_stats

TODAY = date(2026, 12, 5)


def days(**pages):
    return {f"2026-12-{int(k[1:]):02d}": v for k, v in pages.items()}


def test_only_forward_turns_count():
    assert pages_turned(0, 1) == 1  # the cover
    assert pages_turned(1, 3) == 2  # a two-page spread
    assert pages_turned(3, 1) == 0  # going back
    assert pages_turned(3, 3) == 0
    assert pages_turned(3, 40) == 0  # jumping ahead is skipping, not reading


def test_week_is_oldest_first_and_today_last():
    s = reading_stats(days(d5=4, d4=10, d29=99), [], TODAY)
    assert s.week == (0, 0, 0, 0, 0, 10, 4)
    assert s.pages_today == 4 and s.pages_week == 14


def test_streak_counts_up_to_today_or_yesterday():
    assert reading_stats(days(d5=1, d4=1, d3=1), [], TODAY).streak == 3
    # nothing read yet today: the streak is still alive
    assert reading_stats(days(d4=1, d3=1), [], TODAY).streak == 2
    # a missed day ends it
    assert reading_stats(days(d3=1, d2=1), [], TODAY).streak == 0


def test_best_streak_and_gaps():
    s = reading_stats(days(d1=3, d2=3, d3=3, d5=1), [], TODAY)
    assert s.best_streak == 3 and s.streak == 1


def test_finished_this_year():
    s = reading_stats({}, [date(2026, 2, 1), date(2025, 12, 31), date(2026, 12, 5)], TODAY)
    assert s.finished == 3 and s.finished_this_year == 2 and s.anything


def test_nothing_yet_and_bad_rows():
    s = reading_stats({"not a day": 50, "2026-12-05": 0}, [], TODAY)
    assert not s.anything and s.pages_today == 0 and s.streak == 0
