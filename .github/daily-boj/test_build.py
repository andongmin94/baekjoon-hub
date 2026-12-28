"""Run with: python -m unittest discover -s .github/daily-boj"""

from datetime import date, datetime
import unittest
from unittest import mock

import candidates as candidates_module
from build import KST, daily_plan, milestones, recommendation_day


class DailyPlanTest(unittest.TestCase):
    previous = {"2026-11-30": 15915, "2026-12-01": 16647}

    def test_solve_seen_only_on_solved_ac_advances_to_next_morning(self):
        # 16647 was accepted at 10:00 KST but BaekjoonHub never pushed it.
        solved = datetime(2026, 12, 1, 10, 0, tzinfo=KST)
        picks = daily_plan(date(2026, 12, 1), self.previous, [20000, 20001],
                           lambda pid: solved if pid == 16647 else None)
        self.assertEqual(picks["2026-12-01"], 16647)
        self.assertEqual(picks["2026-12-02"], 20000)

    def test_unsolved_pick_stays(self):
        picks = daily_plan(date(2026, 12, 1), self.previous, [16647, 20000],
                           lambda pid: None)
        self.assertEqual(picks, self.previous)

    def test_rebuilding_after_the_advance_keeps_the_same_next_pick(self):
        solved = datetime(2026, 12, 1, 10, 0, tzinfo=KST)
        first = daily_plan(date(2026, 12, 1), self.previous, [20000, 20001],
                           lambda pid: solved)
        again = daily_plan(date(2026, 12, 1), first, [20000, 20001],
                           lambda pid: solved)
        self.assertEqual(again, first)

    def test_unofficial_pick_without_upload_is_replaced_today(self):
        # solved.ac never marks a BOJ 번외 solve, so the pick would never move.
        picks = daily_plan(date(2026, 12, 1), self.previous, [20000], lambda pid: None)
        self.assertEqual(picks["2026-12-01"], 20000)
        self.assertNotIn("2026-12-02", picks)

    def test_uploaded_unofficial_solve_still_waits_for_next_morning(self):
        solved = datetime(2026, 12, 1, 9, 25, tzinfo=KST)
        picks = daily_plan(date(2026, 12, 1), self.previous, [20000], lambda pid: solved)
        self.assertEqual(picks["2026-12-01"], 16647)
        self.assertEqual(picks["2026-12-02"], 20000)


def problem(pid, level, solvers, official=True):
    return {"problemId": pid, "level": level, "solvedUserCount": solvers,
            "givesNoRating": not official, "noRatingReasons": [] if official else ["extra"],
            "judgeIds": [{"ojId": "boj", "problemId": str(pid)}]}


class CandidatesTest(unittest.TestCase):
    def test_total_combines_old_uploads_and_all_solved_ac_pages_without_duplicates(self):
        pages = [{"problems": [problem(pid, 2, 100)], "pageSize": 1, "total": 2} for pid in (2, 3)]
        with mock.patch.object(candidates_module, "_get_json", side_effect=pages) as get:
            self.assertEqual(candidates_module.total_solved("id", "secret", {1: None, 2: None}), 3)
        self.assertEqual(get.call_args.args[-1], {"q": "oj:boj solved_by:andongmin94", "page": 2})

    def test_lowest_tier_keeps_search_order_across_pages_and_skips_uploads(self):
        pages = [
            {"problems": [problem(1330, 1, 999), problem(33165, 1, 5)], "pageSize": 2, "total": 4},
            {"problems": [problem(33170, 1, 500), problem(1712, 2, 999)], "pageSize": 2, "total": 4},
        ]
        with mock.patch.object(candidates_module, "_get_json", side_effect=pages) as get:
            eligible, level = candidates_module.candidates("id", "secret", {1330})
        self.assertEqual(get.call_args.args[-1], {
            "q": "oj:boj solvable:true rated:true -solved_by:andongmin94 tier:b5..r1",
            "page": 2, "sort": "level", "direction": "asc",
        })
        self.assertEqual((eligible, level), ([33165, 33170], 1))
        picks = daily_plan(date(2026, 12, 28), {"2026-12-28": 1712}, eligible, lambda pid: None)
        self.assertEqual(picks, {"2026-12-28": 33165})

    def test_skip_unrated_and_non_boj_problems_before_moving_up_a_tier(self):
        other = problem(3333, 1, 50)
        other["judgeIds"][0]["ojId"] = "doj"
        page = {"problems": [problem(16647, 1, 900, official=False), other, problem(30000, 2, 999)],
                "pageSize": 50, "total": 3}
        with mock.patch.object(candidates_module, "_get_json", return_value=page):
            self.assertEqual(candidates_module.candidates("id", "secret", {}), ([30000], 2))

    def test_progress_uses_the_same_filters_and_uploads_as_the_pick(self):
        page = {"problems": [problem(4, 3, 13), problem(5, 3, 14)], "pageSize": 50, "total": 2}
        with mock.patch.object(candidates_module, "_get_json", side_effect=[page, {"total": 100}]) as get:
            eligible, level = candidates_module.candidates("id", "secret", {4})
            stats = candidates_module.level_progress("id", "secret", level, len(eligible))
        self.assertEqual(get.call_args.args[-1], {"q": "oj:boj solvable:true rated:true tier:b3"})
        self.assertEqual(stats, {"level": 3, "name": "Bronze III", "solved": 99, "total": 100})


class MilestonesTest(unittest.TestCase):
    def test_only_a_new_boj_id_triggers_the_hundredth_solve(self):
        uploads = dict.fromkeys(range(1, 100))
        previous = {"totalSolved": 99}
        for solved_ids, expected in [([99], []), ([99, 100], ["백준 100문제 해결"])]:
            page = {"problems": [problem(pid, 3, 10) for pid in solved_ids],
                    "pageSize": 50, "total": len(solved_ids)}
            with self.subTest(solved_ids=solved_ids), mock.patch.object(candidates_module, "_get_json", return_value=page):
                count = candidates_module.total_solved("id", "secret", uploads)
                current = {"totalSolved": count, "recap": {"day": "2026-12-10"}}
                self.assertEqual(milestones(previous, current), expected)

    def test_crossing_milestones_then_solving_more_keeps_each_message_once_until_six(self):
        previous = {"progress": {"level": 3, "name": "Bronze III", "solved": 99, "total": 100},
                    "totalSolved": 1299, "profile": {"streak": 99, "tier": {"level": 1}}}
        day = recommendation_day(datetime(2026, 12, 13, 5, 59, tzinfo=KST))
        current = {"progress": {"level": 4, "name": "Bronze II", "solved": 10, "total": 100},
                   "totalSolved": 1301, "recap": {"day": day.isoformat()},
                   "profile": {"streak": 100, "countedToday": True, "tier": {"level": 2, "name": "Bronze IV"}}}
        self.assertEqual(milestones({}, current), [])
        messages = milestones(previous, current)
        self.assertEqual(messages, ["Bronze III 백준 문제 모두 해결", "백준 1,300문제 해결",
                                    "solved.ac 스트릭 100일 달성", "Bronze IV 승급"])
        current["recap"]["milestones"] = messages
        self.assertEqual(milestones(current, dict(current, totalSolved=1302)), messages)
        tomorrow = recommendation_day(datetime(2026, 12, 13, 6, tzinfo=KST))
        self.assertEqual(milestones(current, dict(current, recap={"day": tomorrow.isoformat()})), [])

    def test_final_tier_completion_only_celebrated_once(self):
        partial = {"level": 30, "name": "Ruby I", "solved": 9, "total": 10}
        full = {"progress": dict(partial, solved=10), "recap": {"day": "2026-12-12"}}
        self.assertEqual(milestones({"progress": partial}, full), ["Ruby I 백준 문제 모두 해결"])
        self.assertEqual(milestones(full, full), [])


if __name__ == "__main__":
    unittest.main()
