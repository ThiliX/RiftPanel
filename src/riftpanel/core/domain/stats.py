"""Reading stats for Home: pages read, streaks and finished books. Days are the user's own local dates."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

WEEK = 7
MOST_PAGES_PER_TURN = 2  # one page, or one two-page spread; a bigger jump is skipping, not reading


@dataclass(frozen=True, slots=True)
class ReadingStats:
    pages_today: int = 0
    pages_week: int = 0
    streak: int = 0  # days in a row with some reading, up to today (or yesterday, if today has none yet)
    best_streak: int = 0
    finished: int = 0
    finished_this_year: int = 0
    week: tuple[int, ...] = (0,) * WEEK  # pages on each of the last seven days, oldest first

    @property
    def anything(self) -> bool:
        return self.best_streak > 0 or self.finished > 0


def pages_turned(before: int, after: int) -> int:
    """Pages read in one move of the reader: forward by a page or a spread. Going back, or jumping
    ahead, reads nothing new."""
    moved = after - before
    return moved if 0 < moved <= MOST_PAGES_PER_TURN else 0


def reading_stats(pages: Mapping[str, int], finished: Iterable[date | None], today: date) -> ReadingStats:
    """``finished``: the day each finished comic was finished, or None when that isn't known."""
    read_on = {d for d, n in ((_day(k), v) for k, v in pages.items()) if d and n > 0}

    def on(day: date) -> int:
        return max(0, pages.get(day.isoformat(), 0))

    week = tuple(on(today - timedelta(days=back)) for back in range(WEEK - 1, -1, -1))
    streak = 0
    day = today if today in read_on else today - timedelta(days=1)
    while day in read_on:
        streak, day = streak + 1, day - timedelta(days=1)
    best = run = 0
    previous = None
    for day in sorted(read_on):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best, previous = max(best, run), day
    finished = list(finished)
    return ReadingStats(
        pages_today=week[-1],
        pages_week=sum(week),
        streak=streak,
        best_streak=best,
        finished=len(finished),
        finished_this_year=sum(d is not None and d.year == today.year for d in finished),
        week=week,
    )


def _day(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


__all__ = ["ReadingStats", "pages_turned", "reading_stats"]
