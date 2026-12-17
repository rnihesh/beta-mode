"""Keeps a public demo from running up a bill."""

import time
from collections import defaultdict, deque
from datetime import UTC, datetime

from beta_brain import Judge


class OverBudget(RuntimeError):
    pass


class DailyBudget:
    """Counts something per UTC day, such as model calls or seconds of speech."""

    def __init__(self, limit: int) -> None:
        self._limit, self._day, self._used = limit, "", 0

    def _roll(self) -> None:
        today = datetime.now(UTC).date().isoformat()
        if today != self._day:
            self._day, self._used = today, 0

    def left(self) -> int:
        self._roll()
        return max(0, self._limit - self._used)

    def add(self, amount: int) -> None:
        self._roll()
        self._used += amount

    def spend(self) -> None:
        if not self.left():
            raise OverBudget("Daily limit reached")
        self.add(1)


class BudgetedJudge:
    def __init__(self, judge: Judge, budget: DailyBudget) -> None:
        self._judge, self._budget = judge, budget

    async def judge(self, text: str, *, is_call: bool):
        self._budget.spend()
        return await self._judge.judge(text, is_call=is_call)


class RateLimit:
    def __init__(self, times: int, seconds: int) -> None:
        self._times, self._seconds = times, seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, who: str) -> bool:
        now = time.monotonic()
        hits = self._hits[who]
        while hits and hits[0] <= now - self._seconds:
            hits.popleft()
        if len(hits) >= self._times:
            return False
        hits.append(now)
        if len(self._hits) > 10_000:
            self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v})
        return True
