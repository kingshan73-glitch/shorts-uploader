#!/usr/bin/env python3
"""플러스 쇼츠 EP16~19 ↔ 긴 영상 플러스 편 설명 연결(1회용, 2026-12-19). 기본은 미리보기, --apply 로 반영.

쇼츠: 첫 문단 뒤에 그 기능이 시작하는 시각으로 가는 긴 영상 줄. 긴 영상: 쇼츠 재생목록 줄 뒤에 쇼츠 4편 줄.
"""
from __future__ import annotations

import datetime as dt
import json
import sys

import gagyebu_long_upload_1202 as base

LONG = "vJuEzWTZbSM"
CHAPTERS = base.BASE / "ep9_플러스_추가기능4가지/0-기획/chapters_actual.json"
# 쇼츠 ID: (EP, 긴 영상에서 그 기능이 시작하는 장, 긴 영상 설명에 쓸 이름)
PAIR = {
    "kB17OC4mBeI": (16, "sc03", "항목별 예산"),
    "rlEbLKAjYoU": (17, "sc06", "지난달과 비교"),
    "gbwQ00aTZDo": (18, "sc10", "고정비·변동비"),
    "d42YkZ-OWP4": (19, "sc13", "저축률"),
}
MARK = "▶ 긴 영상으로 차근차근"
ANCHOR = "▶ 1분 쇼츠로 보기(시리즈 재생목록)"
BACKUP = base.HERE / "backup_plus_match_1219"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv[1:]
    start = {c["ch"]: int(c["start"] + 1e-6) for c in json.loads(CHAPTERS.read_text(encoding="utf-8"))}
    yt = base.get_service()
    channel = base.assert_channel(yt)
    ids = [*PAIR, LONG]
    videos = {v["id"]: v for v in yt.videos().list(part="snippet,status,localizations", id=",".join(ids)).execute()["items"]}
    if set(videos) != set(ids):
        raise SystemExit(f"[오류] 조회되지 않은 영상: {set(ids) - set(videos)}")
    plan = {}
    for vid, video in videos.items():
        if video["snippet"]["channelId"] != channel:
            raise SystemExit(f"[오류] 다른 채널 영상: {vid}")
        if set(video.get("localizations", {})) - {"ko"}:
            raise SystemExit(f"[오류] 다른 언어 설명이 있습니다: {vid}")
        old = video["snippet"]["description"]
        if vid == LONG:
            lines = [f"  · {name}: https://youtu.be/{s}" for s, (_, _, name) in PAIR.items()]
            if all(x in old for x in lines):
                continue
            rows = old.split("\n")
            at = [i for i, r in enumerate(rows) if r.startswith(ANCHOR)]
            if len(at) != 1 or any(s in old for s in PAIR):
                raise SystemExit("[오류] 긴 영상 설명이 예상과 다릅니다")
            rows[at[0] + 1:at[0] + 1] = ["▶ 이 영상의 기능별 1분 쇼츠", *lines]
            new = "\n".join(rows)
        else:
            ep, ch, _ = PAIR[vid]
            if f"EP{ep}." not in video["snippet"]["title"]:
                raise SystemExit(f"[오류] EP 번호와 제목이 다릅니다: {vid}")
            sec = start[ch]
            line = f"{MARK}(플러스 편 {sec // 60}:{sec % 60:02d}부터, 12/22 저녁 공개): https://youtu.be/{LONG}?t={sec}"
            if line in old:
                continue
            if MARK in old:
                raise SystemExit(f"[오류] 다른 긴 영상 줄이 이미 있습니다: {vid}")
            new = base.insert_after_first_paragraph(old, line)
        if len(new.encode("utf-8")) >= 5000 or "<" in new or ">" in new:
            raise SystemExit(f"[오류] 설명 길이·문자 제한: {vid}")
        plan[vid] = (old, new)
        print(f"--- {vid} {video['snippet']['title']}")
        print("\n".join("+ " + x for x in new.split("\n") if x not in old.split("\n")))
    if not apply:
        print(f"[미리보기] 바꿀 영상 {len(plan)}개, 쓰기 0")
        return 0
    BACKUP.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for vid, (old, new) in plan.items():
        (BACKUP / f"{vid}_{stamp}.json").write_bytes(json.dumps(videos[vid], ensure_ascii=False, indent=1).encode("utf-8"))
        yt.videos().update(part="snippet", body={"id": vid, "snippet": base.preserved_snippet(videos[vid], new)}).execute()
        print("[반영]", vid)
    bad = []
    after = {v["id"]: v for v in yt.videos().list(part="snippet,status", id=",".join(ids)).execute()["items"]}
    for vid in ids:
        b, a = videos[vid], after[vid]
        want = plan[vid][1] if vid in plan else b["snippet"]["description"]
        same = all(b["snippet"].get(k) == a["snippet"].get(k) for k in ("title", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage"))
        if a["snippet"]["description"] != want or not same or b["status"].get("publishAt") != a["status"].get("publishAt"):
            bad.append(vid)
    print("[대조] 전부 일치" if not bad else f"[대조] 다름 — 확인 필요: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
