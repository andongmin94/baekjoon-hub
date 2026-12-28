"""Build the shared bookmark from solved.ac and the last published picks."""

from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
from http.client import HTTPException
import json
from mimetypes import guess_extension
import os
from pathlib import Path
import shutil
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from candidates import USER_AGENT, first_unsolved, level_progress, profile_appearance, solved_since, total_solved


KST = timezone(timedelta(hours=9))
DAY_START_HOUR = 6
PROFILE_ASSETS = {
    "https://cdn.solved.ac/assets/tier/tsp.svg": "tier-e1ae9069314e.svg",
    "https://cdn.solved.ac/profile-bg/8dd4d11bb8452a56af9c377be652203d.png": "background-e310bb57ded5.png",
}


def recommendation_day(instant):
    return (instant.astimezone(KST) - timedelta(hours=DAY_START_HOUR)).date()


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
            messages.append(f'{old["name"]} 백준 문제 모두 해결')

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


def daily_plan(today, previous, first, solved_today):
    day = today.isoformat()
    picks = {date: pid for date, pid in previous.items() if date <= day}
    current = picks.get(max(picks, default=""))
    if current == first:
        return picks
    # A solve today unlocks the next problem now and makes it official at 06:00.
    if current in solved_today:
        day = (today + timedelta(days=1)).isoformat()
    picks[day] = first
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
    today = recommendation_day(datetime.now(KST))
    start = datetime.combine(today, time(DAY_START_HOUR), KST)
    source = Path(__file__).parent
    client_id = os.environ.get("SOLVED_AC_CLIENT_ID", "")
    secret = os.environ.get("SOLVED_AC_CLIENT_SECRET", "")
    first, level = first_unsolved(client_id, secret)
    solved_today = solved_since(client_id, secret, start)
    previous = previous_data(os.environ["PAGES_URL"], today)
    picks = daily_plan(today, previous.get("picks", {}), first, solved_today)
    recap = [{"id": pid, "title": title} for pid, title in solved_today.items()]
    data = {"source": "api", "rule": "until-solved", "picks": picks,
            "recap": {"day": today.isoformat(), "solved": recap}}
    output = Path("_site")
    output.mkdir(exist_ok=True)
    profile = publish_profile(output, client_id, secret)
    if profile is not None:
        data["profile"] = profile
    # If even the last eligible problem was solved, show its completed tier.
    level = level or previous.get("progress", {}).get("level")
    if level:
        try:
            data["progress"] = level_progress(client_id, secret, level)
        except ValueError as error:
            print(f"난이도 진행도를 불러오지 못했습니다: {error}")
    try:
        data["totalSolved"] = total_solved(client_id, secret)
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
