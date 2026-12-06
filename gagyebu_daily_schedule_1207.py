#!/usr/bin/env python
"""가계부 쇼츠를 하루 한 편으로, 긴 영상은 짝 쇼츠와 같은 날로 예약 공개 시각을 당긴다(2026-12-07 팀장 지시).

옛 일정: 쇼츠 월·수·금(EP4 12/7 ~ EP15 2027-01-01), 긴 영상 3~8편은 짝 쇼츠와 같은 날.
새 일정: EP4 12/7(그대로) 다음 날부터 EP5 12/8 … EP15 12/18, 매일 19:00 KST.
         긴 영상은 옛 짝을 그대로 둔다 — 3편=EP5, 4편=EP6, 5편=EP7, 6편=EP8, 7편=EP9, 8편=EP11.
바꾸는 칸은 status.publishAt 하나다. videos.update(part=status)는 보내지 않은 status 칸을 기본값으로 되돌릴 수 있어
지금 status 를 통째로 다시 보내고 publishAt 만 바꾼다(읽기 전용 칸은 뺀다).
기본 실행은 미리보기(읽기만). --apply 면 영상마다 쓰기 직전에 다시 읽어 백업하고, 지금 값이 옛 시각일 때만 고친 뒤
다시 읽어 publishAt 이 새 시각이고 나머지 status·snippet 제목이 그대로인지 대조한다.
이미 새 시각이면 건너뛴다(여러 번 돌려도 안전). 옛 시각도 새 시각도 아니면 아무것도 쓰지 않고 멈춘다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANAGE_TOKEN = HERE / "token_kingshan73_manage.json"
BACKUP_DIR = HERE / "backup_daily_schedule_1207"
EXPECTED_CHANNEL = "@jongsoohan7966"

# video_id: (이름, 옛 publishAt UTC, 새 publishAt UTC) — 19:00 KST = 10:00Z
PLAN = {
    "JW0C4aHoRGw": ("쇼츠 EP5", "2026-12-09T10:00:00Z", "2026-12-08T10:00:00Z"),
    "xk-vw3x_foU": ("쇼츠 EP6", "2026-12-11T10:00:00Z", "2026-12-09T10:00:00Z"),
    "DP0ukxPDVJo": ("쇼츠 EP7", "2026-12-14T10:00:00Z", "2026-12-10T10:00:00Z"),
    "Mr5S4m6hU7I": ("쇼츠 EP8", "2026-12-16T10:00:00Z", "2026-12-11T10:00:00Z"),
    "93_T5yIe7-k": ("쇼츠 EP9", "2026-12-18T10:00:00Z", "2026-12-12T10:00:00Z"),
    "XJqAxfEbd5Q": ("쇼츠 EP10", "2026-12-21T10:00:00Z", "2026-12-13T10:00:00Z"),
    "7hhrTZ3DTkg": ("쇼츠 EP11", "2026-12-23T10:00:00Z", "2026-12-14T10:00:00Z"),
    "mwW4bEnfECI": ("쇼츠 EP12", "2026-12-25T10:00:00Z", "2026-12-15T10:00:00Z"),
    "2a4ajSPUzNA": ("쇼츠 EP13", "2026-12-28T10:00:00Z", "2026-12-16T10:00:00Z"),
    "0Jx3JFhA9XM": ("쇼츠 EP14", "2026-12-30T10:00:00Z", "2026-12-17T10:00:00Z"),
    "0ud0-ZbLZYA": ("쇼츠 EP15", "2027-01-01T10:00:00Z", "2026-12-18T10:00:00Z"),
    "2QiAd4LnI1U": ("긴 영상 3편", "2026-12-09T10:00:00Z", "2026-12-08T10:00:00Z"),
    "aSBZnsqNpGE": ("긴 영상 4편", "2026-12-11T10:00:00Z", "2026-12-09T10:00:00Z"),
    "YlY7afjwmLs": ("긴 영상 5편", "2026-12-14T10:00:00Z", "2026-12-10T10:00:00Z"),
    "Qzm0xWwU9Kc": ("긴 영상 6편", "2026-12-16T10:00:00Z", "2026-12-11T10:00:00Z"),
    "DoMfCJR3rqc": ("긴 영상 7편", "2026-12-18T10:00:00Z", "2026-12-12T10:00:00Z"),
    "rhWhbQ432T0": ("긴 영상 8편", "2026-12-23T10:00:00Z", "2026-12-14T10:00:00Z"),
}
READ_ONLY_STATUS = {"uploadStatus", "failureReason", "rejectionReason", "madeForKids"}


def when(value: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def kst(value: str) -> str:
    return when(value).astimezone(dt.timezone(dt.timedelta(hours=9))).strftime("%m/%d %H:%M")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="실제로 고친다")
    args = parser.parse_args()

    # 계획 자체 검사: 새 시각은 미래·옛 시각보다 이르거나 같음, 쇼츠는 하루 한 편
    now = dt.datetime.now(dt.timezone.utc)
    shorts_days = [new[:10] for name, _, new in PLAN.values() if name.startswith("쇼츠")]
    if len(set(shorts_days)) != len(shorts_days):
        raise RuntimeError("쇼츠 새 날짜가 겹친다")
    for vid, (name, old, new) in PLAN.items():
        if when(new) <= now + dt.timedelta(hours=1) or when(new) > when(old):
            raise RuntimeError(f"{name} {vid}: 새 시각이 이상하다 {old} → {new}")

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(str(MANAGE_TOKEN)))
    me = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    if me["snippet"].get("customUrl", "").lower() != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널이 다름: {me['snippet'].get('customUrl')}")
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    def read(vid: str) -> dict:
        items = yt.videos().list(part="snippet,status", id=vid).execute().get("items", [])
        if len(items) != 1:
            raise RuntimeError(f"{vid}: 영상을 못 찾음")
        return items[0]

    # 0. 대상 확정 — 쓰기 전에 모두 검사한다
    todo = []
    for vid, (name, old, new) in PLAN.items():
        v = read(vid)
        st = v["status"]
        cur = st.get("publishAt")
        if st.get("privacyStatus") != "private":
            raise RuntimeError(f"{name} {vid}: 비공개 예약이 아니다({st.get('privacyStatus')}) — 이미 공개됐으면 손대지 않는다")
        if when(cur) == when(new):
            print(f"그대로  {name:8} {vid}  이미 {kst(new)}")
            continue
        if when(cur) != when(old):
            raise RuntimeError(f"{name} {vid}: 지금 publishAt {cur} 이 옛 {old}·새 {new} 어느 쪽도 아니다")
        print(f"바꿈    {name:8} {vid}  {kst(old)} → {kst(new)}  「{v['snippet']['title'][:40]}」")
        todo.append(vid)
    print(f"바꿀 영상 {len(todo)}개 / 전체 {len(PLAN)}개")
    if not args.apply or not todo:
        if not args.apply:
            print("미리보기만 했다. 반영하려면 --apply")
        return 0

    # 1. 반영 — 영상마다 쓰기 직전 다시 읽어 백업, 옛 시각일 때만 쓴다
    BACKUP_DIR.mkdir(exist_ok=True)
    for vid in todo:
        name, old, new = PLAN[vid]
        before = read(vid)
        with open(BACKUP_DIR / f"{vid}_{stamp}.json", "x", encoding="utf-8") as f:  # 있으면 덮어쓰지 않고 멈춘다
            json.dump(before, f, ensure_ascii=False, indent=1)
        if when(before["status"].get("publishAt")) != when(old) or before["status"].get("privacyStatus") != "private":
            raise RuntimeError(f"{name} {vid}: 쓰기 직전 값이 바뀌었다 — 멈춤")
        status = {k: v for k, v in before["status"].items() if k not in READ_ONLY_STATUS}
        status["publishAt"] = new
        yt.videos().update(part="status", body={"id": vid, "status": status}).execute()
        # 반영 직후 읽으면 옛 값이 나온다(2026-12-07 EP5 실측 — 몇 초 뒤엔 새 값). 새 값이 보일 때까지 최대 60초 다시 읽는다
        for _ in range(12):
            after = read(vid)
            if when(after["status"].get("publishAt")) == when(new):
                break
            time.sleep(5)
        a, b = dict(after["status"]), dict(before["status"])
        if when(a.pop("publishAt", None)) != when(new):
            raise RuntimeError(f"{name} {vid}: 반영 뒤 publishAt 이 {after['status'].get('publishAt')}")
        b.pop("publishAt", None)
        if a != b or after["snippet"]["title"] != before["snippet"]["title"]:
            raise RuntimeError(f"{name} {vid}: 다른 칸이 바뀌었다 before={b} after={a}")
        print(f"반영·대조 OK  {name:8} {vid}  {kst(new)}")
    print(f"완료 {len(todo)}개, 백업 {BACKUP_DIR.name}/*_{stamp}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
