#!/usr/bin/env python
"""가계부 긴 영상(1~8편) 설명란에 쇼츠 재생목록·블로그·크몽 링크 3줄을 넣는다(2026-12-03 팀장 승인).

긴 영상만 크몽·블로그·쇼츠로 가는 길이 없었다(4채널 연계 점검). 주소는 사이트 설정(site_config.py)에서 읽는다.
기본 실행은 미리보기(읽기만). --apply 를 붙이면 영상마다 옛 설명을 백업한 뒤 videos.update 한다.
설명에 이미 있는 주소의 줄은 넣지 않는다(여러 번 돌려도 안전). 크몽 줄 뒤, 없으면 「글로 다시 보기」 줄 뒤에 넣는다.
--md 를 붙이면 각 편 0-기획/유튜브_제목설명.md 의 설명에도 같은 줄을 넣는다(다른 스크립트가 md 로 설명을 다시 만들 때 빠지지 않게).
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
PROMO = Path(r"D:\Claude\kinghama\life\outputs\promo_20261129")
BACKUP_DIR = HERE / "backup_long_links_1203"
EXPECTED_CHANNEL = "@jongsoohan7966"
TITLE = re.compile(r"^엑셀 가계부 (?:만들기 )?(\d+)편")
ANCHOR = "글로 다시 보기"


def config_value(name: str) -> str:
    text = SITE_CONFIG.read_bytes().decode("utf-8")
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def link_lines() -> list[tuple[str, str]]:
    """(주소, 줄) — 크몽 문구는 5~8편 설명과 같게."""
    kmong, shorts, blog = config_value("KMONG_URL"), config_value("YOUTUBE_PLAYLIST_URL"), config_value("NAVER_BLOG_URL")
    return [
        (kmong, f"▶ 열두 달이 다 채워진 완성 서식(전자책): {kmong}"),
        (shorts, f"▶ 1분 쇼츠로 보기(시리즈 재생목록): {shorts}"),
        (blog, f"▶ 블로그 글로 보기: {blog}"),
    ]


def insert_block(description: str, links: list[tuple[str, str]]) -> str:
    """설명에 없는 주소의 줄만 넣는다. 크몽 줄이 이미 있으면 그 뒤, 없으면 마지막 「글로 다시 보기」 줄 뒤."""
    missing = [line for url, line in links if url not in description]
    if not missing:
        return description
    rows = description.split("\n")
    kmong = links[0][0]
    at = [i for i, row in enumerate(rows) if kmong in row] or [i for i, row in enumerate(rows) if ANCHOR in row]
    if not at:
        raise RuntimeError(f"설명에 「{ANCHOR}」 줄이 없음")
    i = at[-1]
    return "\n".join(rows[: i + 1] + missing + rows[i + 1:])


def get_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))


def long_videos(youtube) -> dict[int, dict]:
    channel = youtube.channels().list(part="snippet,contentDetails", mine=True).execute()["items"][0]
    if channel["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {channel['snippet'].get('customUrl')}")
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        page = youtube.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        ids += [item["contentDetails"]["videoId"] for item in page["items"]]
        token = page.get("nextPageToken")
        if not token:
            break
    found: dict[int, list[dict]] = {}
    for start in range(0, len(ids), 50):
        for video in youtube.videos().list(part="snippet,status", id=",".join(ids[start:start + 50])).execute()["items"]:
            m = TITLE.match(video["snippet"]["title"])
            if m:
                found.setdefault(int(m.group(1)), []).append(video)
    dup = {ep: [v["id"] for v in vs] for ep, vs in found.items() if len(vs) != 1}
    if dup:
        raise RuntimeError(f"같은 편 긴 영상이 여러 개: {dup}")
    return {ep: vs[0] for ep, vs in sorted(found.items())}


def preserved_snippet(video: dict, description: str) -> dict:
    old = video["snippet"]
    snippet = {"title": old["title"], "description": description, "categoryId": old["categoryId"]}
    for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
        if key in old:
            snippet[key] = old[key]
    return snippet


def update_md(links: list[tuple[str, str]]) -> None:
    for path in sorted(PROMO.glob("ep*/0-기획/유튜브_제목설명.md")):
        text = path.read_bytes().decode("utf-8")
        head, sep, rest = text.partition("## 설명\n")
        if not sep:
            raise RuntimeError(f"{path}: '## 설명' 절 없음")
        body, sep2, tail = rest.partition("\n## ")
        fixed = insert_block(body, links)
        if fixed == body:
            print(f"md 건너뜀(이미 있음): {path.parent.parent.name}")
            continue
        new = head + sep + fixed + sep2 + tail
        backup = path.with_name(path.stem + "-00_링크3줄전.md")
        if not backup.exists():
            backup.write_bytes(text.encode("utf-8"))
        path.write_bytes(new.encode("utf-8"))
        print(f"md 고침: {path.parent.parent.name}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="실제로 유튜브 설명을 고친다")
    parser.add_argument("--md", action="store_true", help="각 편 유튜브_제목설명.md 도 고친다")
    args = parser.parse_args()
    links = link_lines()
    print("넣을 줄(없는 것만):\n  " + "\n  ".join(line for _, line in links))
    if args.md:
        update_md(links)
    youtube = get_service()
    videos = long_videos(youtube)
    print(f"긴 영상 {len(videos)}편: " + ", ".join(f"{ep}={v['id']}({v['status']['privacyStatus']})" for ep, v in videos.items()))
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for ep, video in videos.items():
        old = video["snippet"].get("description", "")
        new = insert_block(old, links)
        if new == old:
            print(f"{ep}편 {video['id']}: 세 줄 모두 있음 — 건너뜀")
            continue
        if len(new) > 5000:
            raise RuntimeError(f"{ep}편: 설명이 5000자를 넘음({len(new)})")
        print(f"{ep}편 {video['id']}: {len(old)}→{len(new)}자" + ("" if args.apply else " (미리보기)"))
        if not args.apply:
            continue
        BACKUP_DIR.mkdir(exist_ok=True)
        (BACKUP_DIR / f"{video['id']}_{stamp}.json").write_text(
            json.dumps({"id": video["id"], "snippet": video["snippet"]}, ensure_ascii=False, indent=1), encoding="utf-8")
        youtube.videos().update(part="snippet", body={"id": video["id"], "snippet": preserved_snippet(video, new)}).execute()
        for _ in range(5):  # 고친 직후엔 옛 설명이 읽힐 때가 있다(2026-12-03 7편) — 잠깐 기다려 다시 읽는다
            after = youtube.videos().list(part="snippet", id=video["id"]).execute()["items"][0]["snippet"]["description"]
            if after == new:
                break
            time.sleep(3)
        if after != new:
            raise RuntimeError(f"{ep}편: 고친 뒤 설명이 기대와 다름")
        print(f"  반영·대조 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
