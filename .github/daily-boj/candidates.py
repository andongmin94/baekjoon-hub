"""andongmin94의 한국어 미해결 백준 문제 중 가장 낮은 티어를 찾는다."""

from base64 import b64decode
from collections import Counter
from datetime import datetime
from html import unescape
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://solved.ac/api/v4"
BOJ_PROBLEM_URL = "https://www.acmicpc.net/problem/"
PREPARING_LABEL = "problem-label-preparing"
USER_AGENT = "baekjoon-hub-daily/1.0 (+https://github.com/andongmin94/baekjoon-hub)"
HANDLE = "andongmin94"
KOREAN_BOJ = "lang:ko oj:boj"
QUERY = f"{KOREAN_BOJ} -solved_by:{HANDLE} tier:b5..r1"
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


def has_korean_statement(page):
    """Whether a BOJ page has a Korean statement; solved.ac's lang:ko also matches some foreign ones."""
    statement = "".join(re.findall(
        r'<div id="problem_(?:description|input|output)"[^>]*>(.*?)</section>', page, re.S))
    # The other languages of a 다국어 problem, hidden until the reader picks one.
    for encoded in re.findall(r'id="problem-lang-base64"[^>]*>([^<]*)<', page):
        statement += json.dumps(json.loads(b64decode(encoded)), ensure_ascii=False)
    text = unescape(re.sub(r"<[^>]*>", " ", statement))
    if re.search("[가-힣]", text):
        return True
    # An old Korean problem may be only an image, so require enough foreign text.
    return sum(char.isalpha() for char in text) < 20


def skip_reason(problem_id):
    """Why BOJ's own page rules a problem out, which solved.ac does not report, or None."""
    request = Request(f"{BOJ_PROBLEM_URL}{problem_id}", headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=12) as response:
            page = response.read().decode("utf-8", "replace")
    except (OSError, HTTPException) as error:
        print(f"{problem_id}번의 BOJ 문제 페이지를 읽지 못해 채점 준비 중인지, 한국어인지 확인하지 못했습니다: {error}")
        return None
    if PREPARING_LABEL in page:
        return "채점 준비 중"
    if not has_korean_statement(page):
        return "한국어 본문 없음"
    return None


def level_name(level):
    group, rank = divmod(level - 1, 5)
    return f"{GROUPS[group]} {RANKS[rank]}"


def level_progress(client_id, client_secret, level, excluded, remaining):
    group, rank = divmod(level - 1, 5)
    code = GROUPS[group][0].lower() + str(5 - rank)
    # The full tier total is independent of solved.ac's delay after a new upload.
    result = _get_json(client_id, client_secret, "problems", {"q": f"{KOREAN_BOJ} tier:{code}"})
    total = result["total"] - excluded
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
    """Map eligible BOJ IDs in the lowest remaining tier to their solver counts.

    Also return the unpickable IDs seen on the way: unratable ones, which include
    BOJ 번외 (BOJ lists their solves apart from 맞은 문제 and solved.ac never
    marks them solved, so a solve could only be noticed through a BaekjoonHub
    upload), ones BOJ marks 채점 준비 중, which cannot be submitted, and ones
    without a Korean statement.
    Keep counts by level so lower tiers never reduce the current tier's total.
    """
    solved_ids = {int(problem_id) for problem_id in solved}
    minimum_level = None
    eligible = {}
    unofficial = set()
    excluded = Counter()
    reported_missing_field = False
    for problem in _problems(client_id, client_secret, QUERY, sort="level", direction="asc"):
        level = problem["level"]
        if minimum_level is not None and level > minimum_level:
            break
        boj_ids = _boj_ids(problem)
        if "givesNoRating" not in problem and not reported_missing_field:
            print("solved.ac 문제 정보에 givesNoRating 필드가 없어 번외 문제를 거를 수 없습니다: "
                  + ", ".join(sorted(problem)))
            reported_missing_field = True
        # solved.ac rates no BOJ 번외 problem (help.solved.ac/en/problem/level-unusual).
        if problem.get("givesNoRating"):
            print(f"레이팅 불가 문제 {sorted(boj_ids)}를 건너뜁니다: {problem.get('noRatingReasons')}")
            unofficial.update(boj_ids)
            excluded[level] += 1
            continue
        if not boj_ids or not boj_ids.isdisjoint(solved_ids):
            continue
        pid = min(boj_ids)
        reason = skip_reason(pid)
        if reason:
            print(f"{pid}번을 건너뜁니다: {reason}")
            unofficial.update(boj_ids)
            excluded[level] += 1
            continue
        minimum_level = level
        eligible[pid] = max(eligible.get(pid, 0), problem["solvedUserCount"])
    return eligible, unofficial, minimum_level, excluded
