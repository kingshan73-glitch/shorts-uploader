"""쇼츠 EP07~12 설명란에 짝 긴 영상(5~8편) 링크 한 줄을 넣는다 — 팀장 승인(12-03, 쇼츠·긴 영상·블로그·사이트 연계).

EP01~06 은 12/02 gagyebu_long_upload_1202.py 로 같은 줄을 넣었다(형식 동일, 첫 문단 바로 뒤).
쇼츠 ID 는 replace_log_1202.csv 에서 교체가 끝난(delete=ok) 마지막 new_id 를 읽는다 — EP10~12 교체 뒤에 돌린다.
사용: python -X utf8 gagyebu_shorts_longlink_1203.py          # 미리보기(쓰기 0)
      python -X utf8 gagyebu_shorts_longlink_1203.py --apply  # 반영(편당 videos.update 50점)
"""
import argparse
import csv
import sys

import gagyebu_long_replace_1203 as base
from gagyebu_long_upload_1202 import insert_after_first_paragraph

LONG = {5: "YlY7afjwmLs", 6: "Qzm0xWwU9Kc", 7: "DoMfCJR3rqc", 8: "rhWhbQ432T0"}
PAIR = {7: 5, 8: 6, 9: 7, 10: 7, 11: 8, 12: 8}  # 쇼츠 EP → 긴 영상 편
MARK = "▶ 긴 영상으로 차근차근"
BACKUP = base.HERE / "backup_shorts_longlink_1203"
REPLACE_LOG = base.HERE / "replace_log_1202.csv"


def short_ids() -> dict[int, str]:
    done: dict[int, str] = {}
    with REPLACE_LOG.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            ep = int(row["ep"])
            if row.get("delete") == "ok" and row.get("new_id"):
                done[ep] = row["new_id"]
    missing = [ep for ep in PAIR if ep not in done]
    if missing:
        raise SystemExit(f"[오류] 교체가 끝나지 않은 쇼츠 EP: {missing} — EP10~12 교체 뒤에 실행하세요.")
    return done


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    ids = short_ids()
    yt = base.get_service()
    base.assert_channel(yt)
    BACKUP.mkdir(exist_ok=True)
    mismatched = []
    for ep, long_ep in PAIR.items():
        vid = ids[ep]
        video = base.get_video(yt, vid, "snippet,status")
        if video is None:
            raise SystemExit(f"[오류] EP{ep:02d} {vid} 를 찾을 수 없습니다.")
        desc = video["snippet"]["description"]
        line = f"{MARK}(엑셀 가계부 {long_ep}편): https://youtu.be/{LONG[long_ep]}"
        if MARK in desc:
            ok = LONG[long_ep] in desc
            print(f"[EP{ep:02d}] {vid} 이미 있음 — {'맞는 링크' if ok else '다른 링크! 손으로 확인'}")
            if not ok:
                mismatched.append(ep)
            continue
        new = insert_after_first_paragraph(desc, line)
        if len(new.encode("utf-8")) >= 5000 or "<" in new or ">" in new:
            raise SystemExit(f"[오류] EP{ep:02d} 새 설명이 5000바이트 이상이거나 < > 가 있습니다.")
        print(f"[EP{ep:02d}] {vid} → {long_ep}편 {LONG[long_ep]} · 공개 {video['status'].get('publishAt', '')}")
        if not a.apply:
            continue
        (BACKUP / f"{vid}.txt").write_text(desc, encoding="utf-8")
        yt.videos().update(part="snippet", body={"id": vid, "snippet": base.preserved_snippet(video, new)}).execute()
        after = base.get_video(yt, vid, "snippet")["snippet"]["description"]
        if line not in after:
            raise SystemExit(f"[오류] EP{ep:02d} 반영 뒤 재조회에 줄이 없습니다.")
        print(f"[EP{ep:02d}] 반영·재조회 확인")
    if not a.apply:
        print("[모드 확인] YouTube 쓰기 0")
    if mismatched:
        print(f"[확인 필요] 다른 긴 영상 링크가 이미 있는 EP: {mismatched}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
