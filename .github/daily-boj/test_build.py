"""Run with: python -m unittest discover -s .github/daily-boj"""

from base64 import b64encode
from datetime import date, datetime
import json
import unittest
from unittest import mock

import candidates as candidates_module
from build import KST, daily_plan, milestones, recommendation_day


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

    def test_unofficial_pick_without_upload_is_replaced_today(self):
        # solved.ac never marks a BOJ 번외 solve, so the pick would never move.
        picks = daily_plan(date(2026, 12, 1), self.previous, {20000: 5},
                           lambda pid: None, unofficial={16647})
        self.assertEqual(picks["2026-12-01"], 20000)
        self.assertNotIn("2026-12-02", picks)

    def test_uploaded_unofficial_solve_still_waits_for_next_morning(self):
        solved = datetime(2026, 12, 1, 9, 25, tzinfo=KST)
        picks = daily_plan(date(2026, 12, 1), self.previous, {20000: 5},
                           lambda pid: solved, unofficial={16647})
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

    def test_unofficial_problems_are_never_candidates(self):
        page = {"problems": [problem(16647, 1, 900, official=False), problem(20000, 1, 50),
                             problem(30000, 2, 999)],
                "pageSize": 50, "total": 3}
        with mock.patch.object(candidates_module, "_get_json", return_value=page), \
                mock.patch.object(candidates_module, "skip_reason", return_value=None):
            eligible, unofficial, level, excluded = candidates_module.candidates("id", "secret", {})
        self.assertEqual(eligible, {20000: 50})
        self.assertEqual(unofficial, {16647})
        self.assertEqual(excluded[level], 1)

    def test_preparing_problems_are_never_candidates(self):
        # BOJ 10843 shows 채점 준비 중; if it fills its tier, look one tier up.
        page = {"problems": [problem(10843, 1, 900), problem(30000, 2, 999)],
                "pageSize": 50, "total": 2}
        with mock.patch.object(candidates_module, "_get_json", return_value=page), \
                mock.patch.object(candidates_module, "skip_reason", side_effect={10843: "채점 준비 중"}.get):
            eligible, unofficial, level, excluded = candidates_module.candidates("id", "secret", {})
        self.assertEqual(eligible, {30000: 999})
        self.assertEqual(unofficial, {10843})
        self.assertEqual(level, 2)
        self.assertEqual(excluded[level], 0)

    def test_progress_uses_the_same_exclusions_and_uploads_as_the_pick(self):
        page = {"problems": [problem(1, 1, 10, False), problem(2, 3, 11, False),
                             problem(3, 3, 12), problem(4, 3, 13), problem(5, 3, 14)],
                "pageSize": 50, "total": 5}
        with mock.patch.object(candidates_module, "_get_json", side_effect=[page, {"total": 102}]) as get, \
                mock.patch.object(candidates_module, "skip_reason", side_effect={3: "채점 준비 중"}.get):
            eligible, _, level, excluded = candidates_module.candidates("id", "secret", {4})
            stats = candidates_module.level_progress("id", "secret", level, excluded[level], len(eligible))
        self.assertEqual(get.call_args.args[-1], {"q": "lang:ko oj:boj tier:b3"})
        self.assertEqual(stats, {"level": 3, "name": "Bronze III", "solved": 99, "total": 100})


class KoreanStatementTest(unittest.TestCase):
    russian = "<p>У Игната праздник! И по этому поводу ему подарили шоколадку.</p>"

    def page(self, statement, languages=None):
        page = (f'<section id="description"><h2>문제</h2><div id="problem_description" class="problem-text">'
                f'{statement}</div></section>')
        if languages:
            encoded = b64encode(json.dumps(languages).encode()).decode()
            page += f'<div id="problem-lang-base64" style="display:none;">{encoded}</div>'
        return page

    def test_only_foreign_statements_are_rejected(self):
        korean = "<p>두 정수 A와 B를 입력받은 다음, A+B를 출력하시오.</p>"
        for page, expected in [
            (self.page(self.russian), False),  # BOJ 22150: Korean headings around a Russian statement
            (self.page(korean), True),
            (self.page(self.russian, [{"description": korean}]), True),
            (self.page('<p><img src="statement.png"> N M</p>'), True),
        ]:
            with self.subTest(page=page):
                self.assertEqual(candidates_module.has_korean_statement(page), expected)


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
        self.assertEqual(messages, ["Bronze III 한국어 문제 모두 해결", "백준 1,300문제 해결",
                                    "solved.ac 스트릭 100일 달성", "Bronze IV 승급"])
        current["recap"]["milestones"] = messages
        self.assertEqual(milestones(current, dict(current, totalSolved=1302)), messages)
        tomorrow = recommendation_day(datetime(2026, 12, 13, 6, tzinfo=KST))
        self.assertEqual(milestones(current, dict(current, recap={"day": tomorrow.isoformat()})), [])

    def test_final_tier_completion_only_celebrated_once(self):
        partial = {"level": 30, "name": "Ruby I", "solved": 9, "total": 10}
        full = {"progress": dict(partial, solved=10), "recap": {"day": "2026-12-12"}}
        self.assertEqual(milestones({"progress": partial}, full), ["Ruby I 한국어 문제 모두 해결"])
        self.assertEqual(milestones(full, full), [])


if __name__ == "__main__":
    unittest.main()
