#!/usr/bin/env python3
"""쇼츠 시리즈 15편 → 19편(1회용, 2026-12-19). 기본은 미리보기, --apply 로 반영.

1) EP16~19 를 시리즈 재생목록 끝에 차례로 추가 2) 재생목록 제목·설명 3) 쇼츠 19편 설명의 「15편」 → 「19편」.
이미 반영된 것은 건너뛰므로 중간에 끊기면 그대로 다시 실행한다.
"""
from __future__ import annotations

import datetime as dt
import json
import sys

import gagyebu_long_upload_1202 as base

PLAYLIST = "PLTO5SEudfKZc"
ADD = {16: "kB17OC4mBeI", 17: "rlEbLKAjYoU", 18: "gbwQ00aTZDo", 19: "d42YkZ-OWP4"}
FIRST15 = ["FP97Jei4MaQ", "dOAT9DV78qs", "FCr6LvK33pA", "yZGbcrYYecI", "JW0C4aHoRGw",
           "xk-vw3x_foU", "DP0ukxPDVJo", "Mr5S4m6hU7I", "93_T5yIe7-k", "XJqAxfEbd5Q",
           "7hhrTZ3DTkg", "mwW4bEnfECI", "2a4ajSPUzNA", "0Jx3JFhA9XM", "0ud0-ZbLZYA"]
OLD, NEW = "시리즈 「엑셀 가계부 → 자동화」 15편", "시리즈 「엑셀 가계부 → 자동화」 19편"
T_OLD, T_NEW = "(15편 시리즈)", "(19편 시리즈)"
D_OLD = "3단계 카드 문자 자동 수집(EP13~15)"
D_NEW = D_OLD + " → 플러스 추가 기능(EP16~19)"
BACKUP = base.HERE / "backup_series19_1219"


def swap(text: str, old: str, new: str, where: str) -> str:
    # D_NEW 는 D_OLD 를 품고 있어, 새 문구를 뺀 나머지에 옛 문구가 없으면 이미 반영된 것으로 본다
    if text.count(new) == 1 and old not in text.replace(new, ""):
        return text
    if text.count(old) != 1:
        raise SystemExit(f"[오류] 바꿀 문구가 1곳이 아닙니다: {where}")
    return text.replace(old, new)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv[1:]
    yt = base.get_service()
    channel = base.assert_channel(yt)

    def order() -> list[str]:
        return [i["contentDetails"]["videoId"] for i in base.playlist_items(yt, PLAYLIST)]

    def get_videos(ids: list[str]) -> dict:
        return {v["id"]: v for v in yt.videos().list(part="snippet,status,localizations", id=",".join(ids)).execute()["items"]}

    def get_playlist() -> dict:
        return yt.playlists().list(part="snippet,status,localizations", id=PLAYLIST).execute()["items"][0]

    now = order()
    added = [v for v in now if v in ADD.values()]
    first15 = [v for v in now if v not in ADD.values()]
    if first15 != FIRST15 or now != first15 + list(ADD.values())[:len(added)]:
        raise SystemExit(f"[오류] 재생목록 구성이 예상과 다릅니다: {now}")
    want_order = first15 + list(ADD.values())
    todo = want_order[len(now):]

    videos = get_videos(want_order)
    if set(videos) != set(want_order):
        raise SystemExit(f"[오류] 조회되지 않은 영상: {set(want_order) - set(videos)}")
    desc = {}
    for ep, vid in enumerate(want_order, 1):
        video = videos[vid]
        if video["snippet"]["channelId"] != channel or not video["snippet"]["title"].startswith(f"EP{ep}. "):
            raise SystemExit(f"[오류] 채널 또는 EP 번호가 다릅니다: {vid}")
        if set(video.get("localizations", {})) - {"ko"}:
            raise SystemExit(f"[오류] 다른 언어 설명이 있습니다: {vid}")
        desc[vid] = swap(video["snippet"]["description"], OLD, NEW, vid)
    change = [v for v in want_order if desc[v] != videos[v]["snippet"]["description"]]

    pl = get_playlist()
    if set(pl.get("localizations", {})) != {"ko"}:
        raise SystemExit("[오류] 재생목록 언어 구성이 예상과 다릅니다")

    def renamed(src: dict) -> dict:
        return {"title": swap(src["title"], T_OLD, T_NEW, "재생목록 제목"),
                "description": swap(src["description"], D_OLD, D_NEW, "재생목록 설명")}

    snippet = renamed(pl["snippet"])
    ko = renamed(pl["localizations"]["ko"])
    pl_change = any(pl["snippet"][k] != snippet[k] or pl["localizations"]["ko"][k] != ko[k] for k in snippet)

    print("재생목록에 추가:", [videos[v]["snippet"]["title"] for v in todo])
    print("재생목록 문구 변경:", pl_change, snippet["title"], "\n" + snippet["description"])
    print(f"설명 변경 {len(change)}편:", [videos[v]["snippet"]["title"].split(".")[0] for v in change])
    if not apply:
        print("[미리보기] 쓰기 0")
        return 0

    BACKUP.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    before = {"order": now, "playlist": pl, "videos": videos}
    (BACKUP / f"before_{stamp}.json").write_bytes(json.dumps(before, ensure_ascii=False, indent=1).encode("utf-8"))
    for vid in todo:
        yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": PLAYLIST, "position": want_order.index(vid),
            "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        print("[추가]", vid)
    if pl_change:
        yt.playlists().update(part="snippet,localizations", body={
            "id": PLAYLIST, "snippet": {**snippet, "defaultLanguage": pl["snippet"]["defaultLanguage"]},
            "localizations": {"ko": ko}}).execute()
        print("[재생목록 문구]")
    for vid in change:
        yt.videos().update(part="snippet", body={"id": vid, "snippet": base.preserved_snippet(videos[vid], desc[vid])}).execute()
        print("[설명]", vid)

    # 대조 기준은 첫 실행 직전 백업 — 중간에 끊겨 다시 실행해도 첫 상태와 비교한다
    first = json.loads(min(BACKUP.glob("before_*.json")).read_bytes().decode("utf-8"))["videos"]
    bad = []
    if order() != want_order:
        bad.append("재생목록 순서")
    p2 = get_playlist()
    if any(p2["snippet"][k] != snippet[k] or p2["localizations"]["ko"][k] != ko[k] for k in snippet) or p2["status"]["privacyStatus"] != pl["status"]["privacyStatus"]:
        bad.append("재생목록 문구")
    after = get_videos(want_order)
    for vid in want_order:
        b, a = first[vid], after[vid]
        same = all(b["snippet"].get(k) == a["snippet"].get(k) for k in ("title", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage"))
        loc = a.get("localizations", {}).get("ko")
        loc_ok = loc is None if "ko" not in b.get("localizations", {}) else bool(loc) and loc["description"] == desc[vid] and loc["title"] == b["snippet"]["title"]
        flags = all(b["status"].get(k) == a["status"].get(k) for k in ("selfDeclaredMadeForKids", "madeForKids", "containsSyntheticMedia", "license", "embeddable"))
        # 실행 중 예약 시각이 지나 공개된 것은 정상
        went_public = bool(b["status"].get("publishAt")) and a["status"]["privacyStatus"] == "public" and dt.datetime.fromisoformat(b["status"]["publishAt"].replace("Z", "+00:00")) <= dt.datetime.now(dt.timezone.utc)
        sched = went_public or all(b["status"].get(k) == a["status"].get(k) for k in ("publishAt", "privacyStatus"))
        if a["snippet"]["description"] != desc[vid] or not (same and loc_ok and flags and sched):
            bad.append(vid)
    print("[대조] 전부 일치" if not bad else f"[대조] 다름 — 확인 필요: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
