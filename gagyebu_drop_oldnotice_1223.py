#!/usr/bin/env python3
"""쇼츠 EP16~19 설명의 지난 안내 「, 12/22 저녁 공개」만 지운다(1회용, 2026-12-23). 기본은 미리보기, --apply 로 반영.

같은 채널 업로드 전체에서 비슷한 지난 안내가 더 있는지도 읽기만으로 찾아 보여 준다.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

import gagyebu_long_upload_1202 as base

OLD = ", 12/22 저녁 공개)"
NEW = ")"
MARK = "▶ 긴 영상으로 차근차근(플러스 편 "
EPS = {"kB17OC4mBeI": 16, "rlEbLKAjYoU": 17, "gbwQ00aTZDo": 18, "d42YkZ-OWP4": 19}
BACKUP = base.HERE / "backup_drop_oldnotice_1223"
KEEP = ("title", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
STALE = re.compile(r"\d{1,2}/\d{1,2}[^\n]{0,12}공개|공개 예정|곧 공개|저녁 공개")


def fetch(yt, ids):
    out = {}
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,status,localizations", id=",".join(ids[i:i + 50])).execute()["items"]:
            out[v["id"]] = v
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv[1:]
    yt = base.get_service()
    channel = base.assert_channel(yt)
    videos = fetch(yt, list(EPS))
    if set(videos) != set(EPS):
        raise SystemExit(f"[오류] 조회되지 않은 영상: {set(EPS) - set(videos)}")
    plan = {}
    for vid, ep in EPS.items():
        sn = videos[vid]["snippet"]
        if sn["channelId"] != channel or f"EP{ep}." not in sn["title"]:
            raise SystemExit(f"[오류] 채널이나 EP 번호가 다릅니다: {vid}")
        if set(videos[vid].get("localizations", {})) - {"ko"}:
            raise SystemExit(f"[오류] 다른 언어 설명이 있습니다: {vid}")
        if videos[vid]["status"].get("privacyStatus") != "public":
            raise SystemExit(f"[오류] 공개 영상이 아닙니다: EP{ep}")
        if "defaultAudioLanguage" not in sn:  # 빠진 채 보내면 유튜브가 en-US 로 되돌린다
            raise SystemExit(f"[오류] 음성 언어 값이 없습니다: EP{ep}")
        old = sn["description"]
        if OLD not in old and "저녁 공개" in old:
            raise SystemExit(f"[오류] 지난 안내 모양이 예상과 다릅니다: EP{ep}")
        if OLD not in old:
            print(f"[건너뜀] EP{ep}: 지울 문구 없음")
            continue
        rows = [r for r in old.split("\n") if OLD in r]
        if old.count(OLD) != 1 or not rows[0].startswith(MARK):
            raise SystemExit(f"[오류] 예상과 다른 자리입니다: EP{ep} {rows}")
        plan[vid] = old.replace(OLD, NEW)
        print(f"EP{ep}\n- {rows[0]}\n+ {rows[0].replace(OLD, NEW)}")
    if not apply:
        pl = yt.channels().list(part="contentDetails", id=channel).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, tok = [], None
        while True:
            r = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
            ids += [i["contentDetails"]["videoId"] for i in r["items"]]
            tok = r.get("nextPageToken")
            if not tok:
                break
        for vid, v in fetch(yt, ids).items():
            for row in v["snippet"]["description"].split("\n"):
                if STALE.search(row):
                    print(f"[지난 안내 후보] {vid} {v['snippet']['title'][:30]} | {row}")
        print(f"[미리보기] 업로드 {len(ids)}개 훑음 · 바꿀 영상 {len(plan)}개 · 쓰기 0")
        return 0
    BACKUP.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    failed = None
    for vid, new in plan.items():
        (BACKUP / f"{vid}_{stamp}.json").write_bytes(json.dumps(videos[vid], ensure_ascii=False, indent=1).encode("utf-8"))
        try:
            yt.videos().update(part="snippet", body={"id": vid, "snippet": base.preserved_snippet(videos[vid], new)}).execute()
        except Exception as e:  # 중간에 실패해도 멈추고 아래 대조는 꼭 한다
            failed = f"{vid}: {e}"
            print("[실패]", failed)
            break
        print("[반영]", vid)
    after = fetch(yt, list(EPS))
    bad = []
    for vid in EPS:
        b, a = videos[vid], after.get(vid)
        want = plan.get(vid, b["snippet"]["description"])
        if (a is None or a["snippet"]["description"] != want
                or any(b["snippet"].get(k) != a["snippet"].get(k) for k in KEEP)
                or b["status"].get("privacyStatus") != a["status"].get("privacyStatus")):
            bad.append(vid)
    print("[대조] 전부 일치" if not bad else f"[대조] 다름 — 확인 필요: {bad}")
    return 1 if bad or failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
