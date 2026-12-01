"""Run with: python -m unittest discover -s .github/daily-boj"""

from datetime import date, datetime
from pathlib import Path
import re
import unittest

from build import KST, daily_plan


WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "daily-boj.yml"


class DailyPlanTest(unittest.TestCase):
    previous = {"2026-11-30": 15915, "2026-12-01": 16647}

    def test_solve_seen_only_on_solved_ac_advances_to_next_morning(self):
        # 16647 was accepted at 10:00 KST but BaekjoonHub never pushed it.
        solved = datetime(2026, 12, 1, 10, 0, tzinfo=KST)
        picks = daily_plan(date(2026, 12, 1), self.previous, {20000: 5, 20001: 3},
                           lambda pid: solved if pid == 16647 else None)
        self.assertEqual(picks["2026-12-01"], 16647)
        self.assertEqual(picks["2026-12-02"], 20000)

    def test_unsolved_pick_stays(self):
        picks = daily_plan(date(2026, 12, 1), self.previous, {16647: 9, 20000: 5},
                           lambda pid: None)
        self.assertEqual(picks, self.previous)

    def test_rebuilding_after_the_advance_keeps_the_same_next_pick(self):
        solved = datetime(2026, 12, 1, 10, 0, tzinfo=KST)
        first = daily_plan(date(2026, 12, 1), self.previous, {20000: 5, 20001: 5},
                           lambda pid: solved)
        again = daily_plan(date(2026, 12, 1), first, {20000: 5, 20001: 5},
                           lambda pid: solved)
        self.assertEqual(again, first)


class ScheduleTest(unittest.TestCase):
    def test_workflow_polls_at_least_hourly(self):
        # Without a frequent schedule, a solve that BaekjoonHub did not push
        # stays unseen until the next morning.
        text = WORKFLOW.read_text(encoding="utf-8")
        hourly = re.findall(r"cron: '(\S+) \* \* \* \*'", text)
        self.assertTrue(hourly, "daily-boj.yml needs a schedule that runs every hour")


if __name__ == "__main__":
    unittest.main()
