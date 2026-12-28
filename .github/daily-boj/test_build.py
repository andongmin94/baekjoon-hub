"""Run with: python -m unittest discover -s .github/daily-boj"""

from datetime import date, datetime
import unittest
from unittest import mock

import candidates as candidates_module
from build import KST, daily_plan, milestones, recommendation_day


class DailyPlanTest(unittest.TestCase):
    today = date(2026, 12, 28)
    previous = {"2026-12-27": 2581, "2026-12-28": 1330}

    def test_old_github_based_pick_is_replaced_with_first_unsolved(self):
        old = {"2026-12-27": 2581, "2026-12-28": 33165}
        self.assertEqual(daily_plan(self.today, old, 1330, {1271: "엄청난 부자2"}), self.previous)

    def test_unrelated_solve_does_not_advance_pick(self):
        self.assertEqual(daily_plan(self.today, self.previous, 1330, {1271: "엄청난 부자2"}), self.previous)

    def test_solve_on_solved_ac_reserves_next_problem_until_morning(self):
        solved = {1330: "두 수 비교하기"}
        picks = daily_plan(self.today, self.previous, 1809, solved)
        self.assertEqual(picks, {**self.previous, "2026-12-29": 1809})
        self.assertEqual(daily_plan(self.today, picks, 1809, solved), picks)
        self.assertEqual(daily_plan(date(2026, 12, 29), picks, 1809, {}), picks)

    def test_solving_extra_problem_updates_reservation(self):
        picks = {**self.previous, "2026-12-29": 1809}
        solved = {1330: "두 수 비교하기", 1809: "Moo"}
        self.assertEqual(daily_plan(self.today, picks, 2338, solved), {**self.previous, "2026-12-29": 2338})

    def test_last_problem_has_no_next_pick(self):
        picks = daily_plan(self.today, self.previous, None, {1330: "두 수 비교하기"})
        self.assertEqual(picks, {**self.previous, "2026-12-29": None})


def problem(pid, level=1, oj="boj", title=""):
    return {"level": level, "givesNoRating": False,
            "titles": [{"ojId": oj, "language": "en", "title": title}],
            "judgeIds": [{"ojId": oj, "problemId": str(pid)}]}


class CandidatesTest(unittest.TestCase):
    def test_first_unsolved_is_used_even_if_previously_uploaded(self):
        page = {"problems": [problem(1330), problem(1809)], "pageSize": 50, "total": 2}
        with mock.patch.object(candidates_module, "_get_json", return_value=page) as get:
            self.assertEqual(candidates_module.first_unsolved("id", "secret"), (1330, 1))
        get.assert_called_once_with("id", "secret", "problems", {
            "q": "oj:boj solvable:true rated:true -solved_by:andongmin94 tier:b5..r1",
            "page": 1, "sort": "level", "direction": "asc",
        })

    def test_skip_unrated_and_non_boj_problems_across_pages(self):
        pages = [
            {"problems": [dict(problem(16647), givesNoRating=True), problem(1, oj="doj")],
             "pageSize": 2, "total": 3},
            {"problems": [problem(1712, 2)], "pageSize": 2, "total": 3},
        ]
        with mock.patch.object(candidates_module, "_get_json", side_effect=pages):
            self.assertEqual(candidates_module.first_unsolved("id", "secret"), (1712, 2))

    def test_progress_uses_solved_ac_counts_with_identical_filters(self):
        with mock.patch.object(candidates_module, "_get_json", side_effect=[{"total": 187}, {"total": 14}]) as get:
            stats = candidates_module.level_progress("id", "secret", 1)
        filters = "oj:boj solvable:true rated:true tier:b5"
        self.assertEqual([call.args[-1]["q"] for call in get.call_args_list],
                         [filters, filters + " solved_by:andongmin94"])
        self.assertEqual(stats, {"level": 1, "name": "Bronze V", "solved": 14, "total": 187})

    def test_activity_uses_latest_boj_result_since_six_in_korea(self):
        start = datetime(2026, 12, 28, 6, tzinfo=KST)
        first = problem(1330, title="Compare")
        first["titles"].append({"ojId": "boj", "language": "ko", "title": "두 수 비교하기"})
        pages = [
            {"nextCursor": "more", "events": [
                {"type": "unsolved", "occurredAt": "2026-12-28T10:00:00Z", "problem": problem(2338)},
                {"type": "solved", "occurredAt": "2026-12-28T09:00:00Z", "problem": problem(1, oj="doj")},
                {"type": "solved", "occurredAt": "2026-12-28T08:00:00Z", "problem": problem(1809, title="Moo")},
            ]},
            {"nextCursor": "older", "events": [
                {"type": "solved", "occurredAt": "2026-12-28T06:00:00Z", "problem": problem(2338)},
                {"type": "solved", "occurredAt": "2026-12-27T21:00:00Z", "problem": first},
                {"type": "solved", "occurredAt": "2026-12-27T20:59:59Z", "problem": problem(1271)},
            ]},
        ]
        with mock.patch.object(candidates_module, "_get_json", side_effect=pages):
            solves = candidates_module.solved_since("id", "secret", start)
        self.assertEqual(list(solves.items()), [(1809, "Moo"), (1330, "두 수 비교하기")])


class MilestonesTest(unittest.TestCase):
    def test_only_solved_ac_total_triggers_the_hundredth_solve(self):
        previous = {"totalSolved": 99}
        for total, expected in [(99, []), (100, ["백준 100문제 해결"])]:
            with mock.patch.object(candidates_module, "_get_json", return_value={"total": total}) as get:
                count = candidates_module.total_solved("id", "secret")
            get.assert_called_once_with("id", "secret", "problems", {"q": "oj:boj solved_by:andongmin94"})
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
