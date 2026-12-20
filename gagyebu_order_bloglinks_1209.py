#!/usr/bin/env python
"""가계부 쇼츠 제목 맨 앞에 편 번호(EP6.)를 두고, 쇼츠·긴 영상 설명의 블로그 줄을 짝 블로그 글 주소로 바꾼다(2026-12-09 팀장 승인 「둘 다 해줘」).

순서: 쇼츠 피드·채널 쇼츠 탭에서 제목 끝 「EP6」이 잘려 순서가 안 보였다 → 「EP6. 본제목 | 엑셀 가계부 → 자동화 #Shorts」.
블로그: 23개 영상 모두 블로그 첫 화면(blog.naver.com/kinghama)으로만 갔다 → 짝 글 주소로. 주소는 kings-story blog.json posts[].url 에서 읽고,
아직 발행 안 된 글은 건너뛴다(첫 화면 줄 그대로). 글이 발행될 때마다 다시 돌리면 된다(여러 번 돌려도 안전 — 같으면 고치지 않음).
기본은 미리보기(읽기만). --apply 면 영상마다 옛 snippet 을 백업하고 videos.update(part=snippet — 공개 예약 status 는 건드리지 않음) 뒤 다시 읽어 대조한다.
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
BLOG_JSON = Path(r"D:\Claude\kinghama\kings-story\public\data\blog.json")
BACKUP_DIR = HERE / "backup_order_bloglinks_1209"
EXPECTED_CHANNEL = "@jongsoohan7966"
EXPECTED_SHORTS = 15
BLOG_PREFIX = "▶ 블로그 글로 보기"
# 짝 블로그 글 번호(blog.json posts[].no). 근거: life/outputs/blog_series_20261201/series2.mjs 의 S 표(글 ↔ 쇼츠 EP)와
# blog.json posts[].links 의 강좌 ↔ site_config LESSON_LONG_VIDEOS(강좌 ↔ 긴 영상). EP13·EP15 는 짝 글이 없어 첫 화면 그대로.
SHORTS_POSTS = {1: [1], 2: [2], 3: [3], 4: [4], 5: [5], 6: [6], 7: [7], 8: [8], 9: [9], 10: [10], 11: [11], 12: [12], 14: [13]}
LONG_POSTS = {"2Mm0AHqEvHo": [1, 2], "INL-rJQ1XCg": [3, 4], "2QiAd4LnI1U": [5], "aSBZnsqNpGE": [6],
              "YlY7afjwmLs": [7], "Qzm0xWwU9Kc": [8], "DoMfCJR3rqc": [9, 10], "rhWhbQ432T0": [11, 12]}
# 플러스 편 쇼츠(EP16~19, 2026-12-16) ↔ 블로그 14~17편. 블로그 글 번호(no)는 아직 순서표에 없어 제목 앞 「NN)」 로 찾는다 — 글이 blog.json 에 없거나 주소가 없으면 건너뜀.
# 이 4편은 재생목록 맨 뒤(16~19번째, 2026-12-19 부터)이고 영상 ID 로 직접 읽는다. 제목은 바꾸지 않는다.
PLUS_POSTS = {"kB17OC4mBeI": "14)", "rlEbLKAjYoU": "15)", "gbwQ00aTZDo": "16)", "d42YkZ-OWP4": "17)"}
OLD_TITLE = re.compile(r"^(?P<head>.+?) \| 엑셀 가계부 → 자동화 EP(?P<ep>\d+)(?P<end>\(완결\))? #Shorts$")
NEW_TITLE = re.compile(r"^EP(?P<ep>\d+)\. (?P<head>.+?) \| 엑셀 가계부 → 자동화(?P<end>\(완결\))? #Shorts$")
POST_URL = re.compile(r"^https://blog\.naver\.com/kinghama/\d+$")


def config_value(name: str) -> str:
    text = SITE_CONFIG.read_bytes().decode("utf-8")
    found = re.findall(rf'^{name} = "([^"\r\n]+)"', text, flags=re.M)
    if len(found) != 1:
        raise RuntimeError(f"site_config.py: {name} 대입문 {len(found)}개(1개여야 함)")
    return found[0]


def blog_urls() -> dict[int, str]:
    posts = json.loads(BLOG_JSON.read_text(encoding="utf-8"))["posts"]
    urls = {}
    for p in posts:
        u = p.get("url")
        if u:
            if not POST_URL.match(u):
                raise RuntimeError(f"blog.json {p['no']}번 주소 꼴이 이상함: {u}")
            urls[p["no"]] = u
    return urls


def plus_post_nos() -> dict[str, list[int] | None]:
    posts = json.loads(BLOG_JSON.read_text(encoding="utf-8"))["posts"]
    out = {}
    for vid, head in PLUS_POSTS.items():
        hit = [p["no"] for p in posts if str(p.get("title", "")).startswith(head)]
        if len(hit) > 1:
            raise RuntimeError(f"blog.json 에 「{head}」 로 시작하는 글이 {len(hit)}개")
        out[vid] = hit or None
    return out


def ep_of(title: str) -> int:
    m = OLD_TITLE.match(title) or NEW_TITLE.match(title)
    if not m:
        raise RuntimeError(f"쇼츠 제목 꼴을 모름: {title}")
    return int(m["ep"])


def new_title(title: str) -> str:
    if NEW_TITLE.match(title):
        return title
    m = OLD_TITLE.match(title)
    t = f"EP{m['ep']}. {m['head']} | 엑셀 가계부 → 자동화{m['end'] or ''} #Shorts"
    if len(t) > 100:
        raise RuntimeError(f"새 제목이 100자를 넘음({len(t)}): {t}")
    return t


def blog_lines(nos: list[int], urls: dict[int, str]) -> list[str] | None:
    have = [n for n in nos if n in urls]
    if not have:
        return None  # 짝 글이 아직 없음 → 손대지 않음
    if len(nos) == 1:
        return [f"{BLOG_PREFIX}: {urls[have[0]]}"]
    return [f"{BLOG_PREFIX}({n:02d}편): {urls[n]}" for n in have]


def new_description(desc: str, nos: list[int] | None, urls: dict[int, str]) -> str:
    if not nos:
        return desc
    lines = blog_lines(nos, urls)
    if lines is None:
        return desc
    rows = desc.split("\n")
    at = [i for i, r in enumerate(rows) if r.startswith(BLOG_PREFIX)]
    if not at or at != list(range(at[0], at[-1] + 1)):
        raise RuntimeError(f"블로그 줄이 없거나 붙어 있지 않음: {at}")
    return "\n".join(rows[: at[0]] + lines + rows[at[-1] + 1:])


def get_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))


def playlist_ids(yt, pl: str) -> list[str]:
    ids, token = [], None
    while True:
        page = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in page["items"]]
        token = page.get("nextPageToken")
        if not token:
            return ids


def preserved_snippet(video: dict, title: str, description: str) -> dict:
    old = video["snippet"]
    snippet = {"title": title, "description": description, "categoryId": old["categoryId"]}
    for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
        if key in old:
            snippet[key] = old[key]
    return snippet


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="실제로 유튜브 제목·설명을 고친다")
    args = ap.parse_args()
    urls = blog_urls()
    yt = get_service()
    ch = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    if ch["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {ch['snippet'].get('customUrl')}")
    shorts = playlist_ids(yt, config_value("YOUTUBE_PLAYLIST_URL").split("list=", 1)[1])
    # 2026-12-19 부터 재생목록 = 본편 15 + 플러스 편 4(EP16~19). 플러스 편은 아래에서 영상 ID 로 따로 다룬다
    if shorts[EXPECTED_SHORTS:] != list(PLUS_POSTS) or len(set(shorts)) != len(shorts):
        raise RuntimeError(f"쇼츠 재생목록 {len(shorts)}개 — 본편 {EXPECTED_SHORTS}개 뒤에 플러스 편 {len(PLUS_POSTS)}개가 순서대로 있어야 함: {shorts[EXPECTED_SHORTS:]}")
    shorts = shorts[:EXPECTED_SHORTS]
    longs = playlist_ids(yt, config_value("YOUTUBE_LONG_PLAYLIST_URL").split("list=", 1)[1])
    missing = [v for v in LONG_POSTS if v not in longs]
    if missing:
        raise RuntimeError(f"긴 영상 재생목록에 없는 영상: {missing}")
    plus = plus_post_nos()
    ids = shorts + list(LONG_POSTS) + list(PLUS_POSTS)
    by_id = {}
    for k in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,status", id=",".join(ids[k:k + 50])).execute()["items"]:
            by_id[v["id"]] = v
    if any(i not in by_id for i in ids):
        raise RuntimeError(f"조회 안 되는 영상: {[i for i in ids if i not in by_id]}")
    eps = [ep_of(by_id[v]["snippet"]["title"]) for v in shorts]
    if eps != list(range(1, EXPECTED_SHORTS + 1)):
        raise RuntimeError(f"재생목록 순서의 EP 가 1..{EXPECTED_SHORTS} 이 아님: {eps}")
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    # 먼저 23개 전부의 계획을 세우고 검증한다 — 쓰기 도중 뒤쪽에서 멈춰 일부만 반영되는 일을 막는다(덱스 Low)
    plan = []
    for vid in ids:
        video = by_id[vid]
        old_t, old_d = video["snippet"]["title"], video["snippet"].get("description", "")
        if vid in shorts:
            t, nos = new_title(old_t), SHORTS_POSTS.get(ep_of(old_t))
        elif vid in PLUS_POSTS:
            t, nos = old_t, plus[vid]
        else:
            t, nos = old_t, LONG_POSTS[vid]
        d = new_description(old_d, nos, urls)
        if (t, d) == (old_t, old_d):
            print(f"{vid} {old_t[:30]}: 고칠 것 없음")
            continue
        if len(d) > 5000:
            raise RuntimeError(f"{vid}: 설명이 5000자를 넘음")
        # snippet 을 고칠 때 defaultAudioLanguage 를 빼면 en-US 로 돌아간다(Google videos.update 문서, 덱스 Medium) — 없으면 멈춘다
        if not video["snippet"].get("defaultAudioLanguage"):
            raise RuntimeError(f"{vid}: defaultAudioLanguage 가 없어 고치면 언어가 바뀔 수 있음 — 중단")
        plan.append((vid, video, old_t, t, old_d, d))
        print(f"{vid} [{video['status']['privacyStatus']} {video['status'].get('publishAt') or ''}]")
        if t != old_t:
            print(f"  제목: {old_t}\n     → {t}")
        if d != old_d:
            print("  블로그 줄: " + " / ".join(r for r in d.split("\n") if r.startswith(BLOG_PREFIX)))
    changed = len(plan)
    if args.apply:
        KEEP = ("categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")
        for vid, video, old_t, t, old_d, d in plan:
            BACKUP_DIR.mkdir(exist_ok=True)
            (BACKUP_DIR / f"{vid}_{stamp}.json").write_text(
                json.dumps({"id": vid, "snippet": video["snippet"], "status": video["status"]}, ensure_ascii=False, indent=1), encoding="utf-8")
            yt.videos().update(part="snippet", body={"id": vid, "snippet": preserved_snippet(video, t, d)}).execute()
            after = None
            for _ in range(5):  # 고친 직후엔 옛 값이 읽힐 때가 있다(2026-12-03)
                after = yt.videos().list(part="snippet,status", id=vid).execute()["items"][0]
                if (after["snippet"]["title"], after["snippet"]["description"]) == (t, d):
                    break
                time.sleep(3)
            if (after["snippet"]["title"], after["snippet"]["description"]) != (t, d):
                raise RuntimeError(f"{vid}: 고친 뒤 제목·설명이 기대와 다름")
            if (after["status"]["privacyStatus"], after["status"].get("publishAt")) != (video["status"]["privacyStatus"], video["status"].get("publishAt")):
                raise RuntimeError(f"{vid}: 공개 상태·예약 시각이 바뀜 {after['status']}")
            lost = [k for k in KEEP if after["snippet"].get(k) != video["snippet"].get(k)]
            if lost:
                raise RuntimeError(f"{vid}: 고친 뒤 바뀐 필드 {lost}")
            print(f"{vid} 반영·대조 확인(공개 상태·예약·태그·분류·언어 그대로)")
    print(f"대상 {len(ids)}개 중 고칠 것 {changed}개" + ("" if args.apply else " — 미리보기, --apply 로 반영"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
