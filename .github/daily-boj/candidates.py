"""solved.ac 난이도 오름차순으로 가장 쉬운 미해결 백준 문제를 찾는다."""

from datetime import datetime
from http.client import HTTPException
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://solved.ac/api/v4"
USER_AGENT = "baekjoon-hub-daily/1.0 (+https://github.com/andongmin94/baekjoon-hub)"
HANDLE = "andongmin94"
BOJ_FILTERS = "oj:boj solvable:true rated:true"
QUERY = f"{BOJ_FILTERS} -solved_by:{HANDLE} tier:b5..r1"
GROUPS = ("Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ruby")
RANKS = ("V", "IV", "III", "II", "I")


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


def level_name(level):
    group, rank = divmod(level - 1, 5)
    return f"{GROUPS[group]} {RANKS[rank]}"


def level_progress(client_id, client_secret, level, remaining):
    group, rank = divmod(level - 1, 5)
    code = GROUPS[group][0].lower() + str(5 - rank)
    # The full tier total is independent of solved.ac's delay after a new upload.
    result = _get_json(client_id, client_secret, "problems", {"q": f"{BOJ_FILTERS} tier:{code}"})
    total = result["total"]
    if not total or total < remaining:
        raise ValueError("해당 난이도의 전체 문제 수가 추천 목록과 일치하지 않습니다.")
    return {"level": level, "name": level_name(level), "solved": total - remaining, "total": total}


def _problems(client_id, client_secret, query, **params):
    page = 1
    while True:
        result = _get_json(client_id, client_secret, "problems", {"q": query, "page": page, **params})
        yield from result["problems"]
        if not result["problems"] or page * result["pageSize"] >= result["total"]:
            return
        page += 1


def total_solved(client_id, client_secret, submissions):
    # solved.ac lacks older uploads, while BaekjoonHub can miss a submission.
    ids = set(submissions)
    for problem in _problems(client_id, client_secret, f"oj:boj solved_by:{HANDLE}"):
        ids.update(_boj_ids(problem))
    return len(ids)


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
        tier_name = level_name(level)
    background = profile["background"]
    badge = profile["badge"]
    return {
        "tier": {"level": level, "name": tier_name, "imageUrl": f"https://cdn.solved.ac/assets/tier/{icon}.svg"},
        "streak": profile["currentStreak"],
        "countedToday": profile["streakCountedToday"],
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
    """Keep solved.ac's order within the lowest tier left after checking uploads."""
    solved_ids = {int(problem_id) for problem_id in solved}
    minimum_level = None
    eligible = []
    for problem in _problems(client_id, client_secret, QUERY, sort="level", direction="asc"):
        level = problem["level"]
        if minimum_level is not None and level > minimum_level:
            break
        boj_ids = _boj_ids(problem)
        if problem["givesNoRating"] or not boj_ids or not boj_ids.isdisjoint(solved_ids):
            continue
        minimum_level = level
        eligible.append(min(boj_ids))
    return list(dict.fromkeys(eligible)), minimum_level
