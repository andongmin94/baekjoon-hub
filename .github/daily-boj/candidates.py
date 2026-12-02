"""andongmin94의 한국어 미해결 백준 문제 중 가장 낮은 티어를 찾는다."""

import json
from datetime import datetime
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://solved.ac/api/v4"
BOJ_PROBLEM_URL = "https://www.acmicpc.net/problem/"
PREPARING_LABEL = "problem-label-preparing"
USER_AGENT = "baekjoon-hub-daily/1.0 (+https://github.com/andongmin94/baekjoon-hub)"
HANDLE = "andongmin94"
QUERY = f"lang:ko oj:boj -solved_by:{HANDLE} tier:b5..r1"


def _get_json(client_id, client_secret, path, params):
    if not client_id or not client_secret:
        raise ValueError("GitHub Actions에 SOLVED_AC_CLIENT_ID와 SOLVED_AC_CLIENT_SECRET을 등록해 주세요.")
    request = Request(f"{API_URL}/{path}?{urlencode(params)}", headers={
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    })
    request.add_unredirected_header("x-client-id", client_id)
    request.add_unredirected_header("x-client-secret", client_secret)
    try:
        with urlopen(request, timeout=12) as response:
            result = json.load(response)
    except HTTPError as error:
        if error.code in (401, 403):
            reason = error.reason
            if error.headers.get_content_type() == "application/json":
                detail = json.load(error)
                reason = detail.get("error", {}).get("code") or detail.get("title", reason)
            raise ValueError(f"solved.ac API가 요청을 거부했습니다 (HTTP {error.code}, {reason}).") from None
        if error.code == 429:
            raise ValueError("solved.ac API 호출 한도에 도달했습니다.") from None
        raise ValueError(f"solved.ac API 요청이 실패했습니다 (HTTP {error.code}).") from None
    except (OSError, HTTPException):
        raise ValueError("solved.ac API와 통신할 수 없습니다.") from None
    except json.JSONDecodeError:
        raise ValueError("solved.ac API의 응답을 JSON으로 읽을 수 없습니다.") from None
    except ValueError:
        raise ValueError("solved.ac API 요청 또는 응답 형식이 잘못되었습니다.") from None

    if result.get("diagnostics"):
        messages = [item["message"] for item in result["diagnostics"]]
        raise ValueError("solved.ac 검색 조건 오류: " + " / ".join(messages))
    return result


def _boj_ids(problem):
    return {
        int(entry["problemId"])
        for entry in problem["judgeIds"]
        if entry["ojId"] == "boj" and entry["problemId"].isdecimal()
    }


def is_preparing(problem_id):
    """Whether BOJ shows the 채점 준비 중 label, which solved.ac does not report."""
    request = Request(f"{BOJ_PROBLEM_URL}{problem_id}", headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=12) as response:
            page = response.read().decode("utf-8", "replace")
    except (OSError, HTTPException) as error:
        print(f"{problem_id}번의 BOJ 문제 페이지를 읽지 못해 채점 준비 중인지 확인하지 못했습니다: {error}")
        return False
    return PREPARING_LABEL in page


def profile_appearance(client_id, client_secret):
    profile = _get_json(client_id, client_secret, f"users/{HANDLE}", {"lang": "ko"})
    level = profile["tier"] or 0
    icon = f"t{level:02d}"
    if level == 0:
        tier_name = "Unrated"
        if profile["rating"] > 0:
            tier_name, icon = "Novice", "tsp"
    elif level == 31:
        tier_name = "Master"
    else:
        group, rank = divmod(level - 1, 5)
        groups = ("Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ruby")
        ranks = ("V", "IV", "III", "II", "I")
        tier_name = f"{groups[group]} {ranks[rank]}"
    background = profile["background"]
    badge = profile["badge"]
    return {
        "tier": {"name": tier_name, "imageUrl": f"https://cdn.solved.ac/assets/tier/{icon}.svg"},
        "background": {
            "name": background["displayName"], "imageUrl": background["backgroundImageUrl"],
            "preview": background["thumbnailPlaceholder"],
        } if background else None,
        "badge": {"name": badge["name"], "imageUrl": badge["imageUrl"]} if badge else None,
    }


def solved_at(client_id, client_secret, problem_id):
    """Return the latest solve timestamp, or None if the problem is unsolved."""
    params = {"limit": 500}
    while True:
        feed = _get_json(client_id, client_secret, f"users/{HANDLE}/activity/feed", params)
        for event in feed["events"]:
            if event["type"] not in ("solved", "unsolved") or event["problem"] is None:
                continue
            if problem_id not in _boj_ids(event["problem"]):
                continue
            if event["type"] == "unsolved":
                return None
            timestamp = datetime.fromisoformat(event["occurredAt"].replace("Z", "+00:00"))
            if timestamp.utcoffset() is None:
                raise ValueError("solved.ac의 해결 기록에 시간대가 없습니다.")
            return timestamp
        if not feed["nextCursor"]:
            return None
        params["before"] = feed["nextCursor"]


def candidates(client_id, client_secret, solved):
    """Map eligible BOJ IDs in the lowest remaining tier to their solver counts.

    Also return the unpickable IDs seen on the way: unratable ones, which include
    BOJ 번외 (BOJ lists their solves apart from 맞은 문제 and solved.ac never
    marks them solved, so a solve could only be noticed through a BaekjoonHub
    upload), and ones BOJ marks 채점 준비 중, which cannot be submitted.
    """
    solved_ids = {int(problem_id) for problem_id in solved}
    minimum_level = None
    eligible = {}
    unofficial = set()
    reported_missing_field = False
    page = 1
    while True:
        result = _get_json(client_id, client_secret, "problems", {
            "q": QUERY, "sort": "level", "direction": "asc", "page": page,
        })
        for problem in result["problems"]:
            level = problem["level"]
            if minimum_level is not None and level > minimum_level:
                return eligible, unofficial
            boj_ids = _boj_ids(problem)
            if "givesNoRating" not in problem and not reported_missing_field:
                print("solved.ac 문제 정보에 givesNoRating 필드가 없어 번외 문제를 거를 수 없습니다: "
                      + ", ".join(sorted(problem)))
                reported_missing_field = True
            # solved.ac rates no BOJ 번외 problem (help.solved.ac/en/problem/level-unusual).
            if problem.get("givesNoRating"):
                print(f"레이팅 불가 문제 {sorted(boj_ids)}를 건너뜁니다: {problem.get('noRatingReasons')}")
                unofficial.update(boj_ids)
                continue
            if not boj_ids or not boj_ids.isdisjoint(solved_ids):
                continue
            pid = min(boj_ids)
            if is_preparing(pid):
                print(f"채점 준비 중인 문제 {pid}번을 건너뜁니다: {problem.get('noRatingWarnings')}")
                unofficial.update(boj_ids)
                continue
            minimum_level = level
            eligible[pid] = max(eligible.get(pid, 0), problem["solvedUserCount"])
        if not result["problems"] or page * result["pageSize"] >= result["total"]:
            return eligible, unofficial
        page += 1
