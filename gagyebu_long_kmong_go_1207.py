#!/usr/bin/env python
"""긴 영상 8편·15편 재생목록 설명·채널 소개에 남은 크몽 직링크를 사이트 /go/kmong 로 바꾼다(2026-12-07 연계 재점검).

1206 스크립트(gagyebu_shorts_kmong_go_1206.py)는 쇼츠 15편·예고편 2개만 바꿨다. 남은 곳:
- 긴 영상(무료 강좌 재생목록 1~8편): 설명 속 첫 강좌 글(/learn/<slug>.html)의 편 번호로 ?ep=N&from=yt
  (그 편 쇼츠와 같은 yt<편> 칸에 모인다 — 쇼츠·긴 영상을 나누지 않고 '강좌 편'으로 본다)
- 15편 시리즈 재생목록 설명, 채널 소개: ?from=yt (편 없음)
기본 실행은 미리보기(읽기만). --apply 면 옛 값을 백업한 뒤 고치고 다시 읽어 대조한다. 여러 번 돌려도 안전하다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANAGE_TOKEN = HERE / "token_kingshan73_manage.json"
SITE_CONFIG = Path(r"D:\Claude\kinghama\life\ebook\build\site_config.py")
BACKUP_DIR = HERE / "backup_long_kmong_go_1207"
EXPECTED_CHANNEL = "@jongsoohan7966"
EXPECTED_LONG = 8
GO_PATH = "/go/kmong"


def config_text() -> str:
    return SITE_CONFIG.read_bytes().decode("utf-8")


def config_value(text: str, name: str) -> str:
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def lesson_eps(text: str) -> dict[str, int]:
    block = re.search(r"^LESSON_SHORTS = \{(.*?)^\}", text, flags=re.M | re.S)
    if not block:
        raise RuntimeError("site_config.py: LESSON_SHORTS 를 못 찾음")
    eps = {slug: int(ep) for slug, ep in re.findall(r'"([a-z0-9-]+)": \{"ep": (\d{1,2}),', block.group(1))}
    if not eps or len(set(eps.values())) != len(eps):
        raise RuntimeError(f"site_config.py: 강좌 편 번호 표가 이상함({len(eps)}개)")
    return eps


def replace_kmong(description: str, kmong: str, go: str) -> str:
    if kmong not in description:
        return description
    if re.search(re.escape(kmong) + r"[^\s]", description):
        raise RuntimeError("크몽 주소 뒤에 글자가 붙어 있음 — 손으로 확인")
    return description.replace(kmong, go)


def long_go(description: str, site: str, eps: dict[str, int]) -> str:
    slugs = re.findall(re.escape(site) + r"/learn/([a-z0-9-]+)\.html", description)
    if not slugs:
        raise RuntimeError("설명에 강좌 글 링크가 없음")
    if slugs[0] not in eps:
        raise RuntimeError(f"편 번호 없는 강좌 글: {slugs[0]}")
    return f"{site}{GO_PATH}?ep={eps[slugs[0]]}&from=yt"


def wait_equal(read, want: str, what: str) -> None:
    got = ""
    for _ in range(5):  # 고친 직후엔 옛 값이 읽힐 때가 있다(2026-12-03)
        got = read()
        if got == want:
            print("  반영·대조 확인")
            return
        time.sleep(3)
    raise RuntimeError(f"{what}: 고친 뒤 값이 기대와 다름")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="실제로 고친다")
    args = parser.parse_args()
    text = config_text()
    kmong, site = config_value(text, "KMONG_URL"), config_value(text, "SITE")
    series = config_value(text, "YOUTUBE_PLAYLIST_URL").split("list=", 1)[1]
    eps = lesson_eps(text)
    long_playlist = config_value(text, "YOUTUBE_LONG_PLAYLIST_URL").split("list=", 1)[1]
    plain_go = f"{site}{GO_PATH}?from=yt"

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))
    channel = yt.channels().list(part="snippet,brandingSettings", mine=True).execute()["items"][0]
    if channel["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {channel['snippet'].get('customUrl')}")
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")

    def backup(name: str, obj: dict) -> None:
        BACKUP_DIR.mkdir(exist_ok=True)
        (BACKUP_DIR / f"{name}_{stamp}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    changed = 0
    # 1. 긴 영상 8편
    ids, token = [], None
    while True:
        page = yt.playlistItems().list(part="contentDetails", playlistId=long_playlist, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in page["items"]]
        token = page.get("nextPageToken")
        if not token:
            break
    if len(ids) < EXPECTED_LONG or len(set(ids)) != len(ids):  # 예고편이 함께 들어 있다(9개)
        raise RuntimeError(f"긴 영상 재생목록 {len(ids)}개 — {EXPECTED_LONG}개 이상이어야 함")
    videos = {v["id"]: v for v in yt.videos().list(part="snippet,status", id=",".join(ids)).execute()["items"]}
    for vid in ids:
        video = videos[vid]
        old = video["snippet"].get("description", "")
        if kmong not in old:
            print(f"{vid} {video['snippet']['title'][:24]}: 고칠 것 없음")
            continue
        go = long_go(old, site, eps)
        new = replace_kmong(old, kmong, go)
        if len(new) > 5000:
            raise RuntimeError(f"{vid}: 설명이 5000자를 넘음")
        print(f"{vid} {video['snippet']['title'][:24]} [{video['status']['privacyStatus']}]: {go}" + ("" if args.apply else " (미리보기)"))
        changed += 1
        if args.apply:
            backup(vid, {"id": vid, "snippet": video["snippet"]})
            old_s = video["snippet"]
            snippet = {"title": old_s["title"], "description": new, "categoryId": old_s["categoryId"]}
            for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
                if key in old_s:
                    snippet[key] = old_s[key]
            yt.videos().update(part="snippet", body={"id": vid, "snippet": snippet}).execute()
            wait_equal(lambda: yt.videos().list(part="snippet", id=vid).execute()["items"][0]["snippet"]["description"], new, vid)

    # 2. 15편 시리즈 재생목록 설명
    pl = yt.playlists().list(part="snippet", id=series).execute()["items"][0]
    old = pl["snippet"].get("description", "")
    new = replace_kmong(old, kmong, plain_go)
    if new == old:
        print(f"재생목록 {series}: 고칠 것 없음")
    else:
        print(f"재생목록 {series} {pl['snippet']['title'][:24]}: {plain_go}" + ("" if args.apply else " (미리보기)"))
        changed += 1
        if args.apply:
            backup(f"playlist_{series}", pl)
            body = {"id": series, "snippet": {"title": pl["snippet"]["title"], "description": new}}
            if "defaultLanguage" in pl["snippet"]:
                body["snippet"]["defaultLanguage"] = pl["snippet"]["defaultLanguage"]
            yt.playlists().update(part="snippet", body=body).execute()
            wait_equal(lambda: yt.playlists().list(part="snippet", id=series).execute()["items"][0]["snippet"]["description"], new, series)

    # 3. 채널 소개 — brandingSettings 는 빠진 칸이 지워지므로 읽은 그대로 보내고 description 만 바꾼다
    branding = channel["brandingSettings"]
    old = branding.get("channel", {}).get("description", "")
    new = replace_kmong(old, kmong, plain_go)
    if new == old:
        print("채널 소개: 고칠 것 없음")
    else:
        print(f"채널 소개: {plain_go}" + ("" if args.apply else " (미리보기)"))
        changed += 1
        if args.apply:
            backup("channel_branding", branding)
            body_branding = json.loads(json.dumps(branding))
            body_branding["channel"]["description"] = new
            yt.channels().update(part="brandingSettings", body={"id": channel["id"], "brandingSettings": body_branding}).execute()
            def read_branding():
                return yt.channels().list(part="brandingSettings", id=channel["id"]).execute()["items"][0]["brandingSettings"]
            wait_equal(lambda: read_branding()["channel"].get("description", ""), new, "채널 소개")
            after = read_branding()
            after["channel"].pop("description", None)
            before = json.loads(json.dumps(branding))
            before["channel"].pop("description", None)
            if after.get("channel") != before.get("channel"):
                raise RuntimeError("채널 소개 외 다른 설정이 바뀜 — 백업과 대조 필요")
    print(f"고칠 것 {changed}개" + ("" if args.apply else " — 미리보기, --apply 로 반영"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
