"""Build the shared bookmark from the repository and the last published picks."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
import json
from mimetypes import guess_extension
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import NamedTuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from candidates import USER_AGENT, candidates, level_progress, profile_appearance, solved_at, total_solved


KST = timezone(timedelta(hours=9))
PROFILE_ASSETS = {
    "https://cdn.solved.ac/assets/tier/tsp.svg": "tier-e1ae9069314e.svg",
    "https://cdn.solved.ac/profile-bg/8dd4d11bb8452a56af9c377be652203d.png": "background-e310bb57ded5.png",
}


class Submission(NamedTuple):
    at: datetime
    title: str


def recommendation_day(instant):
    return (instant.astimezone(KST) - timedelta(hours=6)).date()


def solved_in_repository():
    names = subprocess.check_output(
        ["git", "ls-tree", "-rz", "--name-only", "HEAD", "--", "백준"]
    ).decode("utf-8").split("\0")
    pattern = re.compile(r"^백준/[^/]+/(\d+)\.\s*([^/]+)")
    submissions = {}
    for name in names:
        match = pattern.match(name)
        if not match:
            continue
        pid = int(match[1])
        previous = submissions.setdefault(pid, None)
        if not name.endswith("/README.md"):
            continue
        text = Path(name).read_text(encoding="utf-8")
        stamp = re.search(r"^### 제출 일자\s+(\d{4}년 \d{1,2}월 \d{1,2}일 \d{1,2}:\d{2}:\d{2})", text, re.M)
        if stamp:
            at = datetime.strptime(stamp[1], "%Y년 %m월 %d일 %H:%M:%S").replace(tzinfo=KST)
            if previous is None or at < previous.at:
                heading = re.match(rf"# \[[^\]]+\] (.+) - {pid}\s*$", text.splitlines()[0])
                submissions[pid] = Submission(at, heading[1] if heading else match[2].strip())
    return submissions


def recap_for_day(submissions, today):
    records = [
        (pid, sub) for pid, sub in submissions.items()
        if sub is not None and recommendation_day(sub.at) == today
    ]
    records.sort(key=lambda item: item[1].at, reverse=True)
    return {
        "day": today.isoformat(),
        "solved": [{"id": pid, "title": sub.title} for pid, sub in records],
    }


def previous_data(base_url, today):
    url = base_url.rstrip("/") + "/picks.json?run=" + os.environ["GITHUB_RUN_ID"]
    try:
        with urlopen(url, timeout=25) as response:
            published = json.load(response)
            if published["source"] != "api":
                return {}
            picks = published["picks"]
            if published.get("rule") != "until-solved":
                # Discard the old daily rotation's unearned advance.
                published["picks"] = {day: pid for day, pid in picks.items() if day <= today.isoformat()}
            return published
    except HTTPError as error:
        # The first deployment has no published history yet.
        if error.code == 404:
            return {}
        raise


def milestones(previous, data):
    # Later submissions on the same recommendation day keep the earlier celebrations.
    recap = previous.get("recap", {})
    messages = list(recap.get("milestones", [])) if recap.get("day") == data["recap"]["day"] else []
    old = previous.get("progress")
    current = data.get("progress")
    if old and current and old["solved"] < old["total"]:
        if current["level"] > old["level"] or (
            current["level"] == old["level"] and current["solved"] == current["total"]
        ):
            messages.append(f'{old["name"]} 한국어 문제 모두 해결')

    count = data.get("totalSolved")
    if count is not None and "totalSolved" in previous:
        for hundred in range(previous["totalSolved"] // 100 + 1, count // 100 + 1):
            messages.append(f"백준 {hundred * 100:,}문제 해결")

    profile = data.get("profile", {})
    before = previous.get("profile", {})
    if profile:
        streak = profile["streak"]
        if (profile["countedToday"] and streak > before.get("streak", streak)
                and (streak in (7, 30, 50) or streak % 100 == 0 or streak % 365 == 0)):
            messages.append(f"solved.ac 스트릭 {streak:,}일 달성")
        tier = profile["tier"]
        if tier["level"] > before.get("tier", {}).get("level", tier["level"]):
            messages.append(f'{tier["name"]} 승급')
    return list(dict.fromkeys(messages))


def completion_time(problem, submissions, client_id, secret, now):
    if problem not in submissions:
        return solved_at(client_id, secret, problem)
    # Older uploads without a timestamp still prove completion as of this build.
    record = submissions[problem]
    return record.at if record is not None else now


def daily_plan(today, previous, eligible, get_completion, unofficial=frozenset()):
    day = today.isoformat()
    picks = {date: pid for date, pid in previous.items() if date <= day}
    current = picks.get(max(picks, default=""))
    effective = day
    if current is not None:
        if current in eligible:
            print(f"{current}번은 solved.ac 검색에서 아직 안 푼 문제로 나옵니다.")
            return picks
        completed = get_completion(current)
        if completed is not None:
            print(f"{current}번 해결 시각: {completed.isoformat()}")
            next_morning = recommendation_day(completed) + timedelta(days=1)
            effective = max(today, next_morning).isoformat()
        elif current in unofficial:
            # Nothing would ever prove a solve, so replace it from today.
            print(f"{current}번은 번외이거나 채점 준비 중이거나 한국어 본문이 없는 문제라 오늘부터 다른 문제로 바꿉니다.")
        else:
            print(f"{current}번의 해결 기록을 저장소와 solved.ac 활동 피드에서 찾지 못했습니다.")
            return picks

    last_used = {pid: date for date, pid in sorted(picks.items())}
    reserved = previous.get(effective)
    if eligible:
        # Keep the existing tie-breakers when equally many users solved the problems.
        picks[effective] = min(eligible, key=lambda pid: (
            -eligible[pid], pid != reserved, last_used.get(pid, ""), pid,
        ))
    elif current is not None:
        picks[effective] = None
    return picks


def publish_profile(output, client_id, secret):
    try:
        profile = profile_appearance(client_id, secret)
    except ValueError as error:
        print(f"프로필을 불러오지 못했습니다: {error}")
        return None

    # Serve the images from Pages because browsers block direct CDN embeds.
    for field in ("background", "tier", "badge"):
        item = profile[field]
        if item is None:
            continue
        image_url = item["imageUrl"]
        preview = item.pop("preview", None)
        if image_url in PROFILE_ASSETS:
            filename = PROFILE_ASSETS[image_url]
            shutil.copyfile(Path(__file__).with_name("profile-assets") / filename, output / filename)
            item["imageUrl"] = filename
            continue
        request = Request(image_url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=12) as response:
                media_type = response.headers.get_content_type()
                extension = guess_extension(media_type)
                if not media_type.startswith("image/") or not extension:
                    raise ValueError(f"unexpected image type {media_type}")
                image = response.read()
        except (OSError, HTTPException, ValueError) as error:
            print(f"프로필 이미지({field})를 불러오지 못했습니다: {error}")
            item["imageUrl"] = preview
            continue
        filename = f"{field}-{sha256(image).hexdigest()[:12]}{extension}"
        (output / filename).write_bytes(image)
        item["imageUrl"] = filename
    return profile


def main():
    now = datetime.now(KST)
    today = recommendation_day(now)
    source = Path(__file__).parent
    client_id = os.environ.get("SOLVED_AC_CLIENT_ID", "")
    secret = os.environ.get("SOLVED_AC_CLIENT_SECRET", "")
    submissions = solved_in_repository()
    eligible, unofficial, level, excluded = candidates(client_id, secret, submissions)
    previous = previous_data(os.environ["PAGES_URL"], today)
    picks = daily_plan(today, previous.get("picks", {}), eligible,
                       lambda pid: completion_time(pid, submissions, client_id, secret, now),
                       unofficial)
    data = {"source": "api", "rule": "until-solved", "picks": picks,
            "recap": recap_for_day(submissions, today)}
    output = Path("_site")
    output.mkdir(exist_ok=True)
    profile = publish_profile(output, client_id, secret)
    if profile is not None:
        data["profile"] = profile
    # If even the last eligible problem was solved, show its completed tier.
    level = level or previous.get("progress", {}).get("level")
    if level:
        try:
            data["progress"] = level_progress(client_id, secret, level, excluded[level], len(eligible))
        except ValueError as error:
            print(f"난이도 진행도를 불러오지 못했습니다: {error}")
    try:
        data["totalSolved"] = total_solved(client_id, secret, submissions)
    except ValueError as error:
        print(f"백준 해결 수를 불러오지 못했습니다: {error}")
    data["recap"]["milestones"] = milestones(previous, data)
    shutil.copyfile(source / "index.html", output / "index.html")
    (output / "picks.json").write_text(
        json.dumps(data, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
