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


def total_solved(client_id, client_secret, filters="oj:boj"):
    query = f"{filters} solved_by:{HANDLE}"
    return _get_json(client_id, client_secret, "problems", {"q": query})["total"]


def level_progress(client_id, client_secret, level):
    group, rank = divmod(level - 1, 5)
    code = GROUPS[group][0].lower() + str(5 - rank)
    filters = f"{BOJ_FILTERS} tier:{code}"
    total = _get_json(client_id, client_secret, "problems", {"q": filters})["total"]
    solved = total_solved(client_id, client_secret, filters)
    if not total or total < solved:
        raise ValueError("해당 난이도의 전체 문제 수와 해결한 문제 수가 맞지 않습니다.")
    return {"level": level, "name": level_name(level), "solved": solved, "total": total}


def _problems(client_id, client_secret, query, **params):
    page = 1
    while True:
        result = _get_json(client_id, client_secret, "problems", {"q": query, "page": page, **params})
        yield from result["problems"]
        if not result["problems"] or page * result["pageSize"] >= result["total"]:
            return
        page += 1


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


def solved_since(client_id, client_secret, start):
    """Latest BOJ solves since the 06:00 boundary, newest first."""
    params = {"limit": 500}
    solved = {}
    seen = set()
    while True:
        feed = _get_json(client_id, client_secret, f"users/{HANDLE}/activity/feed", params)
        for event in feed["events"]:
            timestamp = datetime.fromisoformat(event["occurredAt"].replace("Z", "+00:00"))
            if timestamp.utcoffset() is None:
                raise ValueError("solved.ac의 해결 기록에 시간대가 없습니다.")
            if timestamp < start:
                return solved
            problem = event["problem"]
            if event["type"] not in ("solved", "unsolved") or problem is None:
                continue
            ids = _boj_ids(problem)
            if not ids or not ids.isdisjoint(seen):
                continue
            # The newest event wins, including a solve revoked after a rejudge.
            seen.update(ids)
            if event["type"] == "solved":
                titles = [t for t in problem["titles"] if t["ojId"] == "boj"]
                title = next((t for t in titles if t["language"] == "ko"), titles[0] if titles else None)
                solved[min(ids)] = title["title"] if title else None
        if not feed["nextCursor"]:
            return solved
        params["before"] = feed["nextCursor"]


def first_unsolved(client_id, client_secret):
    """Use the first BOJ problem in solved.ac's ascending difficulty order."""
    for problem in _problems(client_id, client_secret, QUERY, sort="level", direction="asc"):
        ids = _boj_ids(problem)
        if ids and not problem["givesNoRating"]:
            return min(ids), problem["level"]
    return None, None
