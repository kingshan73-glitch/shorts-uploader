#!/usr/bin/env python
"""가계부 쇼츠 15편·쇼츠 예고편·긴 영상 예고편 설명란에 블로그 줄을 넣고, 괄호에 붙은 강좌 주소를 떼어 낸다(2026-12-04 팀장 승인).

4채널 점검에서 쇼츠 → 블로그 길이 하나도 없었고(설명란 16개), 긴 영상 예고편에도 블로그 줄이 없었다.
EP7·EP9 는 「(… 무료 강좌 ▶ 주소?ep=7)」처럼 닫는 괄호가 주소에 붙어 편 번호 집계가 빠질 수 있다 → 괄호를 벗긴다.
주소는 사이트 설정(site_config.py)에서 읽는다. 기본 실행은 미리보기(읽기만). --apply 면 영상마다 옛 설명을 백업한 뒤 videos.update 하고 다시 읽어 대조한다.
여러 번 돌려도 안전하다(블로그 주소가 이미 있으면 줄을 넣지 않고, 벗길 괄호가 없으면 그대로).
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
BACKUP_DIR = HERE / "backup_shorts_blog_1204"
EXPECTED_CHANNEL = "@jongsoohan7966"
TRAILERS = ["9PS0-gZ26Ro", "d9qTUXsLqvk"]  # 쇼츠 예고편 · 긴 영상 예고편(어느 쪽 재생목록 설정에도 ID 가 없다)
EXPECTED_SHORTS = 15
NOTE = "※ 쇼츠에서는 링크가 눌리지 않을 수 있어요"
WRAPPED = re.compile(r"^\((.*https://\S+\?ep=\d+)\)$")  # 줄 전체가 괄호이고 닫는 괄호가 주소 끝에 붙은 경우


def config_value(name: str) -> str:
    text = SITE_CONFIG.read_bytes().decode("utf-8")
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def fix(description: str, kmong: str, blog: str) -> str:
    rows = [(WRAPPED.match(r).group(1) if WRAPPED.match(r) else r) for r in description.split("\n")]
    if blog not in description:
        at = [i for i, r in enumerate(rows) if r.startswith(NOTE)] or [i for i, r in enumerate(rows) if kmong in r]
        if not at:
            raise RuntimeError("설명에 크몽 줄이 없어 블로그 줄 자리를 못 정함")
        i = at[-1]
        rows = rows[: i + 1] + [f"▶ 블로그 글로 보기: {blog}"] + rows[i + 1:]
    return "\n".join(rows)


def get_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))


def targets(youtube, shorts_playlist: str) -> list[dict]:
    channel = youtube.channels().list(part="snippet", mine=True).execute()["items"][0]
    if channel["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {channel['snippet'].get('customUrl')}")
    ids, token = [], None
    while True:
        page = youtube.playlistItems().list(part="contentDetails", playlistId=shorts_playlist, maxResults=50, pageToken=token).execute()
        ids += [item["contentDetails"]["videoId"] for item in page["items"]]
        token = page.get("nextPageToken")
        if not token:
            break
    if len(ids) != EXPECTED_SHORTS or len(set(ids)) != len(ids):
        raise RuntimeError(f"쇼츠 재생목록 영상 {len(ids)}개(중복 제거 {len(set(ids))}) — {EXPECTED_SHORTS}개여야 함")
    ids += [t for t in TRAILERS if t not in ids]
    videos = youtube.videos().list(part="snippet,status", id=",".join(ids)).execute()["items"]
    by_id = {v["id"]: v for v in videos}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise RuntimeError(f"조회 안 되는 영상: {missing}")
    return [by_id[i] for i in ids]


def preserved_snippet(video: dict, description: str) -> dict:
    old = video["snippet"]
    snippet = {"title": old["title"], "description": description, "categoryId": old["categoryId"]}
    for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
        if key in old:
            snippet[key] = old[key]
    return snippet


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="실제로 유튜브 설명을 고친다")
    args = parser.parse_args()
    kmong, blog, playlist_url = config_value("KMONG_URL"), config_value("NAVER_BLOG_URL"), config_value("YOUTUBE_PLAYLIST_URL")
    playlist = playlist_url.split("list=", 1)[1]
    youtube = get_service()
    videos = targets(youtube, playlist)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    changed = 0
    for video in videos:
        vid, title = video["id"], video["snippet"]["title"][:24]
        old = video["snippet"].get("description", "")
        new = fix(old, kmong, blog)
        if new == old:
            print(f"{vid} {title}: 고칠 것 없음")
            continue
        if len(new) > 5000:
            raise RuntimeError(f"{vid}: 설명이 5000자를 넘음({len(new)})")
        unwrapped = sum(1 for r in old.split("\n") if WRAPPED.match(r))
        print(f"{vid} {title} [{video['status']['privacyStatus']}]: {len(old)}→{len(new)}자"
              + (f", 괄호 벗김 {unwrapped}줄" if unwrapped else "") + ("" if args.apply else " (미리보기)"))
        changed += 1
        if not args.apply:
            continue
        BACKUP_DIR.mkdir(exist_ok=True)
        (BACKUP_DIR / f"{vid}_{stamp}.json").write_text(
            json.dumps({"id": vid, "snippet": video["snippet"]}, ensure_ascii=False, indent=1), encoding="utf-8")
        youtube.videos().update(part="snippet", body={"id": vid, "snippet": preserved_snippet(video, new)}).execute()
        after = ""
        for _ in range(5):  # 고친 직후엔 옛 설명이 읽힐 때가 있다(2026-12-03)
            after = youtube.videos().list(part="snippet", id=vid).execute()["items"][0]["snippet"]["description"]
            if after == new:
                break
            time.sleep(3)
        if after != new:
            raise RuntimeError(f"{vid}: 고친 뒤 설명이 기대와 다름")
        print("  반영·대조 확인")
    print(f"대상 {len(videos)}개 중 고칠 것 {changed}개" + ("" if args.apply else " — 미리보기, --apply 로 반영"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
