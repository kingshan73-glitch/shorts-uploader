#!/usr/bin/env python3
"""긴 영상 1~8편 제목에 검색어 「엑셀 가계부 만들기」 넣기(1회용, 2026-12-22). 기본은 미리보기, --apply 로 반영.

「엑셀 가계부 N편 — …」 → 「엑셀 가계부 만들기 N편 — …」. 제목 말고는 아무것도 바꾸지 않는다.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time

import gagyebu_long_upload_1202 as base

EPS = {
    "2Mm0AHqEvHo": 1, "INL-rJQ1XCg": 2, "2QiAd4LnI1U": 3, "aSBZnsqNpGE": 4,
    "YlY7afjwmLs": 5, "Qzm0xWwU9Kc": 6, "DoMfCJR3rqc": 7, "rhWhbQ432T0": 8,
}
BACKUP = base.HERE / "backup_long_titles_1222"
PARTS = "snippet,status,localizations"
KEEP = ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")


def read(yt) -> dict:
    return {v["id"]: v for v in yt.videos().list(part=PARTS, id=",".join(EPS)).execute()["items"]}


def differences(before: dict, after: dict, want: str, renamed: bool = True) -> list[str]:
    b, a = before["snippet"], after["snippet"]
    bad = [k for k in KEEP if b.get(k) != a.get(k)]
    if a["title"] != want:
        bad.append("title")
    ko_b, ko_a = before.get("localizations", {}).get("ko"), after.get("localizations", {}).get("ko")
    if ko_b is not None and (ko_a or {}).get("title") != (want if renamed else ko_b.get("title")):
        bad.append("ko title")
    if (ko_b or {}).get("description") != (ko_a or {}).get("description"):
        bad.append("ko description")
    if before["status"].get("privacyStatus") != after["status"].get("privacyStatus"):
        bad.append("privacyStatus")
    return bad


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv[1:]
    yt = base.get_service()
    channel = base.assert_channel(yt)
    videos = read(yt)
    if set(videos) != set(EPS):
        raise SystemExit(f"[오류] 조회되지 않은 영상: {set(EPS) - set(videos)}")
    plan, want = {}, {}  # want: 8편 전부의 새 제목(다시 실행해도 이미 바뀐 편까지 대조한다)
    for vid, ep in EPS.items():
        video = videos[vid]
        old = video["snippet"]["title"]
        if video["snippet"]["channelId"] != channel:
            raise SystemExit(f"[오류] 다른 채널 영상: {vid}")
        if video["status"].get("privacyStatus") != "public":
            raise SystemExit(f"[오류] 공개 영상이 아닙니다: {vid}")
        if set(video.get("localizations", {})) - {"ko"}:
            raise SystemExit(f"[오류] 다른 언어 제목이 있습니다: {vid}")
        prefix, wanted = f"엑셀 가계부 {ep}편 — ", f"엑셀 가계부 만들기 {ep}편 — "
        if old.startswith(wanted):
            want[vid] = old
            continue
        if not old.startswith(prefix):
            raise SystemExit(f"[오류] 제목이 예상과 다릅니다: {vid} {old}")
        new = wanted + old[len(prefix):]
        if len(new) > 100 or "<" in new or ">" in new:
            raise SystemExit(f"[오류] 제목 길이·문자 제한: {vid}")
        plan[vid] = want[vid] = new
        print(f"{vid}\n  - {old}\n  + {new} ({len(new)}자)")
    if not apply:
        print(f"[미리보기] 바꿀 영상 {len(plan)}개, 쓰기 0")
        return 0
    BACKUP.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    for vid in plan:
        (BACKUP / f"{vid}_{stamp}.json").write_bytes(json.dumps(videos[vid], ensure_ascii=False, indent=1).encode("utf-8"))
    for vid, new in plan.items():
        now = yt.videos().list(part=PARTS, id=vid).execute()["items"]  # 그사이 스튜디오에서 고쳤으면 덮어쓰지 않는다
        if not now or differences(videos[vid], now[0], videos[vid]["snippet"]["title"], renamed=False):
            raise SystemExit(f"[중단] 읽은 뒤 영상 정보가 바뀌었습니다: {vid}")
        snippet = base.preserved_snippet(videos[vid], videos[vid]["snippet"]["description"])
        snippet["title"] = new
        yt.videos().update(part="snippet", body={"id": vid, "snippet": snippet}).execute()
        print("[반영]", vid)
    origin = {}  # 맨 처음 백업(없으면 이번에 읽은 값)과 견준다
    for vid in EPS:
        first = sorted(BACKUP.glob(f"{vid}_*.json"))
        origin[vid] = json.loads(first[0].read_text(encoding="utf-8")) if first else videos[vid]
    bad = {}
    for _ in range(6):  # 반영 직후에는 옛 값이 올 수 있어 몇 초 간격으로 다시 읽는다
        after = read(yt)
        bad = {v: d for v, new in want.items() if (d := differences(origin[v], after[v], new) if v in after else ["조회 안 됨"])}
        if not bad:
            break
        time.sleep(5)
    print("[대조] 전부 일치" if not bad else f"[대조] 다름 — 확인 필요: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
