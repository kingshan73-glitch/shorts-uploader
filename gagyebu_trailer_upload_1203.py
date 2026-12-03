"""가계부 강좌 예고편 2개(가로 1440p · 세로 쇼츠)를 비공개 예약으로 올린다 — 팀장 승인(12-03).

사용: python -X utf8 gagyebu_trailer_upload_1203.py          # 미리보기(YouTube 쓰기 0)
      python -X utf8 gagyebu_trailer_upload_1203.py --apply  # 실제 업로드
체크포인트 trailer_upload_log_1203.csv — 이미 올라간 것은 다시 올리지 않는다.
"""
import argparse
import csv
import datetime as dt
import sys
from pathlib import Path

import gagyebu_long_replace_1203 as base

PROMO = base.PROMO_ROOT if hasattr(base, "PROMO_ROOT") else Path(r"D:\Claude\kinghama\life\outputs\promo_20261129")
LOG = base.HERE / "trailer_upload_log_1203.csv"
PUBLISH_KST = "2026-12-03 17:00"

COMMON_DESC = """가계부, 쓰다가 포기했나요? 계산은 엑셀이 하게 만들면 됩니다.
엑셀 가계부 무료 강좌 8편 — 영상을 멈춰 가며 자기 엑셀에서 그대로 따라 하면 1년 가계부가 완성됩니다.

▶ 1편부터 보기: https://youtu.be/2Mm0AHqEvHo
▶ 전체 강좌 재생목록(1~8편, 무료): https://www.youtube.com/playlist?list={playlist}
▶ 연습 파일 무료 · 글로 다시 보기: https://gagyebu-guide.vercel.app/
▶ 직접 만들기 귀찮다면 — 열두 달이 다 채워진 완성 서식(전자책): https://kmong.com/gig/865311

1편 표와 합계 · 2편 항목별 합계 · 3편 다음 달로 잇기 · 4편 통장 맞추기
5편 통장·카드별 합계 · 6편 할부 자동 계산 · 7편 이월과 검산 · 8편 연간 요약과 시작 서식
"""

ITEMS = {
    "long": {
        "file": PROMO / "예고편" / "예고편-04_배경음_1440p.mp4",
        "thumbnail": PROMO / "예고편" / "예고편-04_썸네일.png",
        "title": "엑셀 가계부 무료 강좌 예고편 — 8편이면 1년 가계부 완성",
        "extra": "\n#엑셀가계부 #가계부 #엑셀",
    },
    "shorts": {
        "file": PROMO / "예고편" / "예고편-04_쇼츠.mp4",
        "thumbnail": None,
        "title": "가계부 쓰다 포기했다면? 계산은 엑셀이 하게 | 엑셀 가계부 무료 강좌 8편 #Shorts",
        "extra": "\n#Shorts #엑셀가계부 #가계부",
    },
}
TAGS = ["엑셀가계부", "엑셀 가계부 만들기", "가계부 엑셀", "엑셀 기초", "가계부 서식", "엑셀 수식"]


def publish_at_utc() -> str:
    local = dt.datetime.strptime(PUBLISH_KST, "%Y-%m-%d %H:%M").replace(tzinfo=base.KST)
    return local.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_log() -> dict:
    if not LOG.exists():
        return {}
    with LOG.open(encoding="utf-8-sig", newline="") as f:
        return {r["key"]: r for r in csv.DictReader(f)}


def save_log(rows: dict) -> None:
    with LOG.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["key", "video_id", "thumbnail", "publishAt"])
        w.writeheader()
        for r in rows.values():
            w.writerow(r)


def body(key: str, playlist_id: str) -> dict:
    item = ITEMS[key]
    return {
        "snippet": {
            "title": item["title"],
            "description": COMMON_DESC.format(playlist=playlist_id) + item["extra"],
            "tags": TAGS, "categoryId": "27", "defaultLanguage": "ko", "defaultAudioLanguage": "ko",
        },
        "status": {
            "privacyStatus": "private", "publishAt": publish_at_utc(),
            "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
        },
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    if dt.datetime.now(base.KST) >= dt.datetime.strptime(PUBLISH_KST, "%Y-%m-%d %H:%M").replace(tzinfo=base.KST):
        raise SystemExit(f"[오류] 예약 시각 {PUBLISH_KST} 이 이미 지났습니다 — PUBLISH_KST 를 고치세요.")
    for key, item in ITEMS.items():
        for f in (item["file"], item["thumbnail"]):
            if f is not None and not Path(f).is_file():
                raise SystemExit(f"[오류] 파일 없음: {f}")
    yt = base.get_service()
    print(f"[채널 확인] {base.assert_channel(yt)}")
    playlist_id = base.find_playlist(yt)["id"]
    rows = load_log()
    for key, item in ITEMS.items():
        r = rows.setdefault(key, {"key": key, "video_id": "", "thumbnail": "", "publishAt": publish_at_utc()})
        print(f"[{key}] {item['title']} · publishAt={publish_at_utc()} · 기존 ID={r['video_id'] or '-'}")
        if not a.apply:
            continue
        if not r["video_id"]:
            r["video_id"] = base.upload_video(yt, Path(item["file"]), body(key, playlist_id))
            save_log(rows)
            print(f"[{key}] 업로드 완료: {r['video_id']}")
        if item["thumbnail"] and r["thumbnail"] != "ok":
            from googleapiclient.http import MediaFileUpload
            yt.thumbnails().set(videoId=r["video_id"],
                                media_body=MediaFileUpload(str(item["thumbnail"]), mimetype="image/png")).execute()
            r["thumbnail"] = "ok"
            save_log(rows)
            print(f"[{key}] 썸네일 완료")
    if not a.apply:
        print("[모드 확인] YouTube 쓰기 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
