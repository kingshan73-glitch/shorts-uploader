#!/usr/bin/env python
"""긴 영상 8편·15편 재생목록 설명·채널 소개에 남은 크몽 직링크를 사이트 /go/kmong 로 바꾼다(2026-12-07 연계 재점검).

1206 스크립트(gagyebu_shorts_kmong_go_1206.py)는 쇼츠 15편·예고편 2개만 바꿨다. 남은 곳:
- 긴 영상(무료 강좌 재생목록 1~8편): 그 영상의 첫 강좌(site_config LESSON_LONG_VIDEOS 순서)의 편 번호로 ?ep=N&from=yt
  (그 편 쇼츠와 같은 yt<편> 칸에 모인다 — 쇼츠·긴 영상을 나누지 않고 '강좌 편'으로 본다)
- 15편 시리즈 재생목록 설명(+ 한국어 번역 설명), 채널 소개(+ 번역 설명): ?from=yt (편 없음)
영상은 기본 언어가 ko 라 snippet 을 고치면 ko 번역도 같이 바뀐다(2026-12-07 실측). 재생목록·채널 번역은 따로 고친다.
기본 실행은 미리보기(읽기만). --apply 면 쓰기 직전에 다시 읽어 백업하고, 고친 뒤 다시 읽어 바뀌면 안 되는 칸까지 대조한다.
여러 번 돌려도 안전하다(크몽 직링크가 없으면 그대로).
"""
from __future__ import annotations

import argparse
import copy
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
LONG_TRAILER = "d9qTUXsLqvk"  # 긴 영상 예고편 — 무료 강좌 재생목록에 함께 있고 1206 에 이미 고쳤다
GO_PATH = "/go/kmong"


def config_value(text: str, name: str) -> str:
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def config_block(text: str, name: str) -> str:
    block = re.search(rf"^{name} = \{{(.*?)^\}}", text, flags=re.M | re.S)
    if not block:
        raise RuntimeError(f"site_config.py: {name} 를 못 찾음")
    return block.group(1)


def lesson_eps(text: str) -> dict[str, int]:
    eps = {s: int(e) for s, e in re.findall(r'"([a-z0-9-]+)": \{"ep": (\d{1,2}),', config_block(text, "LESSON_SHORTS"))}
    if not eps or len(set(eps.values())) != len(eps):
        raise RuntimeError("site_config.py: LESSON_SHORTS 편 번호가 비었거나 겹침")
    return eps


def long_first_slug(text: str) -> dict[str, str]:
    """긴 영상 ID → 그 영상이 다루는 첫 강좌(설정 순서)."""
    first: dict[str, str] = {}
    for slug, vid in re.findall(r'"([a-z0-9-]+)": \{"part": \d+, "video_id": "([A-Za-z0-9_-]{11})"', config_block(text, "LESSON_LONG_VIDEOS")):
        first.setdefault(vid, slug)
    if not first:
        raise RuntimeError("site_config.py: LESSON_LONG_VIDEOS 가 비었음")
    return first


def replace_kmong(description: str, kmong: str, go: str) -> str:
    if kmong not in description:
        return description
    if re.search(re.escape(kmong) + r"[^\s]", description):
        raise RuntimeError("크몽 주소 뒤에 글자가 붙어 있음 — 손으로 확인")
    return description.replace(kmong, go)


def replace_localizations(locs: dict, kmong: str, go: str) -> dict:
    out = copy.deepcopy(locs)
    for value in out.values():
        if "description" in value:
            value["description"] = replace_kmong(value["description"], kmong, go)
    return out


def wait_until(read, ok, what: str):
    got = None
    for _ in range(5):  # 고친 직후엔 옛 값이 읽힐 때가 있다(2026-12-03)
        got = read()
        if ok(got):
            return got
        time.sleep(3)
    raise RuntimeError(f"{what}: 고친 뒤 값이 기대와 다름 — 백업({BACKUP_DIR.name})과 대조")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="실제로 고친다")
    args = parser.parse_args()
    text = SITE_CONFIG.read_bytes().decode("utf-8")
    kmong, site = config_value(text, "KMONG_URL"), config_value(text, "SITE")
    series = config_value(text, "YOUTUBE_PLAYLIST_URL").split("list=", 1)[1]
    long_playlist = config_value(text, "YOUTUBE_LONG_PLAYLIST_URL").split("list=", 1)[1]
    eps, first_slug = lesson_eps(text), long_first_slug(text)
    plain_go = f"{site}{GO_PATH}?from=yt"

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))
    me = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    if me["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {me['snippet'].get('customUrl')}")
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    def backup(name: str, obj: dict) -> None:
        BACKUP_DIR.mkdir(exist_ok=True)
        with open(BACKUP_DIR / f"{name}_{stamp}.json", "x", encoding="utf-8") as f:  # 있으면 덮어쓰지 않고 멈춘다
            json.dump(obj, f, ensure_ascii=False, indent=1)

    # 0. 대상 확정 — 쓰기 전에 모두 검사한다
    ids, token = [], None
    while True:
        page = yt.playlistItems().list(part="contentDetails", playlistId=long_playlist, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in page["items"]]
        token = page.get("nextPageToken")
        if not token:
            break
    expected = set(first_slug) | {LONG_TRAILER}
    if len(ids) != len(set(ids)) or set(ids) != expected:
        raise RuntimeError(f"긴 영상 재생목록이 설정과 다름: 더 있음 {sorted(set(ids) - expected)}, 없음 {sorted(expected - set(ids))}")
    videos = {v["id"]: v for v in yt.videos().list(part="snippet", id=",".join(ids)).execute()["items"]}
    if set(videos) != set(ids):
        raise RuntimeError(f"조회 안 되는 영상: {sorted(set(ids) - set(videos))}")
    def long_link(vid: str, description: str) -> str:
        slug = first_slug.get(vid)
        found = re.findall(re.escape(site) + r"/learn/([a-z0-9-]+)\.html", description)
        if not slug or slug not in eps or not found or found[0] != slug:
            raise RuntimeError(f"{vid}: 설명 첫 강좌 링크({found[:1]})가 설정의 첫 강좌({slug})와 다름 — 손으로 확인")
        go = f"{site}{GO_PATH}?ep={eps[slug]}&from=yt"
        if len(replace_kmong(description, kmong, go)) > 5000:
            raise RuntimeError(f"{vid}: 설명이 5000자를 넘음")
        return go

    plan = []
    for vid in ids:
        old = videos[vid]["snippet"].get("description", "")
        if kmong not in old:
            print(f"{vid} {videos[vid]['snippet']['title'][:24]}: 고칠 것 없음")
            continue
        go = long_link(vid, old)
        plan.append((vid, go))
        print(f"{vid} {videos[vid]['snippet']['title'][:24]}: {go}" + ("" if args.apply else " (미리보기)"))
    pl = yt.playlists().list(part="snippet,localizations", id=series).execute()["items"][0]
    pl_change = kmong in pl["snippet"].get("description", "") or any(kmong in v.get("description", "") for v in (pl.get("localizations") or {}).values())
    print(f"재생목록 {series}: " + (plain_go + ("" if args.apply else " (미리보기)") if pl_change else "고칠 것 없음"))
    ch = yt.channels().list(part="brandingSettings,localizations", id=me["id"]).execute()["items"][0]
    ch_change = kmong in ch["brandingSettings"].get("channel", {}).get("description", "") or any(kmong in v.get("description", "") for v in (ch.get("localizations") or {}).values())
    if ch_change and "defaultLanguage" not in ch["brandingSettings"].get("channel", {}):
        raise RuntimeError("채널 기본 언어가 비어 있음 — 그대로 보내면 en 으로 바뀌므로 멈춤")
    print("채널 소개: " + (plain_go + ("" if args.apply else " (미리보기)") if ch_change else "고칠 것 없음"))
    total = len(plan) + pl_change + ch_change
    if not args.apply:
        print(f"고칠 것 {total}개 — 미리보기, --apply 로 반영")
        return 0

    # 1. 긴 영상 — 쓰기 직전에 다시 읽어 그 값으로 백업·전송
    for vid, go in plan:
        fresh = yt.videos().list(part="snippet,localizations", id=vid).execute()["items"][0]
        backup(vid, fresh)
        s = fresh["snippet"]
        if kmong not in s.get("description", ""):
            print(f"{vid}: 그사이 고쳐져 건너뜀")
            continue
        go = long_link(vid, s.get("description", ""))  # 다시 읽은 설명으로 편 번호를 다시 확인한다
        new = replace_kmong(s.get("description", ""), kmong, go)
        body = {"title": s["title"], "description": new, "categoryId": s["categoryId"]}
        for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
            if key in s:
                body[key] = s[key]
        yt.videos().update(part="snippet", body={"id": vid, "snippet": body}).execute()
        keep = {k: s.get(k) for k in ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")}
        wait_until(lambda: yt.videos().list(part="snippet", id=vid).execute()["items"][0]["snippet"],
                   lambda a: a.get("description") == new and {k: a.get(k) for k in keep} == keep, vid)
        print(f"{vid}: 반영·대조 확인")

    # 2. 재생목록 — localizations 를 빼고 보내면 번역이 지워지므로 같이 보낸다
    if pl_change:
        fresh = yt.playlists().list(part="snippet,localizations", id=series).execute()["items"][0]
        backup(f"playlist_{series}", fresh)
        s = fresh["snippet"]
        snippet = {"title": s["title"], "description": replace_kmong(s.get("description", ""), kmong, plain_go)}
        if "defaultLanguage" in s:
            snippet["defaultLanguage"] = s["defaultLanguage"]
        body, part = {"id": series, "snippet": snippet}, "snippet"
        if fresh.get("localizations"):
            body["localizations"] = replace_localizations(fresh["localizations"], kmong, plain_go)
            part = "snippet,localizations"
        yt.playlists().update(part=part, body=body).execute()
        wait_until(lambda: yt.playlists().list(part="snippet,localizations", id=series).execute()["items"][0],
                   lambda a: a["snippet"].get("description") == snippet["description"] and a["snippet"]["title"] == s["title"]
                   and a["snippet"].get("defaultLanguage") == s.get("defaultLanguage")
                   and a.get("localizations") == body.get("localizations", fresh.get("localizations")), series)
        print(f"재생목록 {series}: 반영·대조 확인")

    # 3. 채널 — brandingSettings 는 빠진 칸이 지워지므로 방금 읽은 그대로 보내고 description 만 바꾼다. 번역은 따로
    if ch_change:
        fresh = yt.channels().list(part="brandingSettings,localizations", id=me["id"]).execute()["items"][0]
        backup("channel", fresh)
        channel = copy.deepcopy(fresh["brandingSettings"]["channel"])
        if "defaultLanguage" not in channel:
            raise RuntimeError("채널 기본 언어가 비어 있음 — 멈춤")
        channel["description"] = replace_kmong(channel.get("description", ""), kmong, plain_go)
        yt.channels().update(part="brandingSettings", body={"id": me["id"], "brandingSettings": {"channel": channel}}).execute()
        locs = None
        if fresh.get("localizations"):
            locs = replace_localizations(fresh["localizations"], kmong, plain_go)
            yt.channels().update(part="localizations", body={"id": me["id"], "localizations": locs}).execute()
        wait_until(lambda: yt.channels().list(part="brandingSettings,localizations", id=me["id"]).execute()["items"][0],
                   lambda a: a["brandingSettings"].get("channel") == channel and a.get("localizations") == (locs or fresh.get("localizations")),
                   "채널")
        print("채널 소개: 반영·대조 확인")
    print(f"고칠 것 {total}개 반영 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
