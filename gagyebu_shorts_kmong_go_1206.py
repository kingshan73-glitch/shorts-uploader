#!/usr/bin/env python
"""가계부 쇼츠 15편·쇼츠 예고편·긴 영상 예고편 설명란의 크몽 직링크를 사이트 /go/kmong?ep=N&from=yt 로 바꾼다(2026-12-06 크몽 판매 점검 5순위).

지금은 설명란 크몽 링크가 kmong.com 직링크라 유튜브 → 크몽 클릭이 하나도 안 잡힌다. 사이트 /go/kmong 은 같은 크몽 주소로 302 하면서
from=yt 클릭을 편 번호별(out:<날짜> 의 yt<편>)로 센다(life 63321e8 — 이 커밋이 배포된 뒤에만 --apply).
편 번호는 같은 설명의 무료 강좌 주소(?ep=N)에서 읽고, 없으면(예고편) ?from=yt 만.
주소는 사이트 설정(site_config.py)에서 읽는다. 기본 실행은 미리보기(읽기만). --apply 면 영상마다 옛 설명을 백업한 뒤 videos.update 하고 다시 읽어 대조한다.
여러 번 돌려도 안전하다(크몽 직링크가 없으면 그대로).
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
BACKUP_DIR = HERE / "backup_shorts_kmong_go_1206"
EXPECTED_CHANNEL = "@jongsoohan7966"
TRAILERS = ["9PS0-gZ26Ro", "d9qTUXsLqvk"]  # 쇼츠 예고편 · 긴 영상 예고편(어느 쪽 재생목록 설정에도 ID 가 없다)
EXPECTED_SHORTS = 15
GO_PATH = "/go/kmong"


def config_value(name: str) -> str:
    text = SITE_CONFIG.read_bytes().decode("utf-8")
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def fix(description: str, kmong: str, site: str) -> str:
    if kmong not in description:
        return description
    # 크몽 주소 뒤에 다른 글자가 붙은 꼴(…/865311/x)은 건드리지 않고 멈춘다
    if re.search(re.escape(kmong) + r"[^\s]", description):
        raise RuntimeError("크몽 주소 뒤에 글자가 붙어 있음 — 손으로 확인")
    eps = sorted(set(re.findall(re.escape(site) + r"/[^\s?]*\?ep=(\d{1,2})(?!\d)", description)))
    if len(eps) > 1:
        raise RuntimeError(f"설명에 편 번호가 여러 개: {eps}")
    go = f"{site}{GO_PATH}?" + (f"ep={eps[0]}&" if eps else "") + "from=yt"
    return description.replace(kmong, go)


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
    kmong, site, playlist_url = config_value("KMONG_URL"), config_value("SITE"), config_value("YOUTUBE_PLAYLIST_URL")
    playlist = playlist_url.split("list=", 1)[1]
    youtube = get_service()
    videos = targets(youtube, playlist)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    changed = 0
    for video in videos:
        vid, title = video["id"], video["snippet"]["title"][:24]
        old = video["snippet"].get("description", "")
        new = fix(old, kmong, site)
        if new == old:
            print(f"{vid} {title}: 고칠 것 없음")
            continue
        if len(new) > 5000:
            raise RuntimeError(f"{vid}: 설명이 5000자를 넘음({len(new)})")
        link = re.search(re.escape(site + GO_PATH) + r"\S*", new).group(0)
        print(f"{vid} {title} [{video['status']['privacyStatus']}]: {len(old)}→{len(new)}자, {link}" + ("" if args.apply else " (미리보기)"))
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
