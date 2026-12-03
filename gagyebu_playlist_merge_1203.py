"""긴 영상 재생목록 하나로 묶기 — 팀장 승인(12-03, 「권장대로」).

같은 재생목록(ID 유지 → 사이트·설명 링크 그대로)에서:
  1. 이름 「엑셀 가계부 무료 강좌 — 엑셀 기초 4편」 → NEW_TITLE
  2. 맨 앞에 가로 예고편, 끝에 5~8편 차례로 추가(이미 있으면 건너뜀)
  3. 긴 영상 1~8편·예고편 2편 설명의 재생목록 안내 줄 문구만 「전체 강좌 재생목록(1~8편)」으로
사용: python -X utf8 gagyebu_playlist_merge_1203.py          # 미리보기(쓰기 0)
      python -X utf8 gagyebu_playlist_merge_1203.py --apply  # 반영
"""
import argparse
import json
import sys

import gagyebu_long_replace_1203 as base

PLAYLIST_ID = "PLWfPF486chFU"
OLD_TITLE = "엑셀 가계부 무료 강좌 — 엑셀 기초 4편"
NEW_TITLE = "엑셀 가계부 무료 강좌 — 8편이면 1년 가계부 완성"
TRAILER = "d9qTUXsLqvk"
ORDER = [TRAILER, "2Mm0AHqEvHo", "INL-rJQ1XCg", "2QiAd4LnI1U", "aSBZnsqNpGE",
         "YlY7afjwmLs", "Qzm0xWwU9Kc", "DoMfCJR3rqc", "rhWhbQ432T0"]
DESC_IDS = ORDER[1:] + [TRAILER, "9PS0-gZ26Ro"]
URL = f"https://www.youtube.com/playlist?list={PLAYLIST_ID}"
NEW_LABEL = "▶ 전체 강좌 재생목록(1~8편, 무료): "
OLD_LINES = (f"재생목록: {URL}", f"▶ 1단계 엑셀 기초 4편(무료): {URL}", f"▶ 재생목록(엑셀 기초 4편): {URL}")
BACKUP = base.HERE / "backup_playlist_merge_1203"


def new_description(desc: str) -> str:
    lines = desc.split("\n")
    hits = [i for i, l in enumerate(lines) if l.rstrip() in OLD_LINES]
    if len(hits) > 1:
        raise SystemExit(f"[오류] 재생목록 줄이 {len(hits)}개 — 손으로 확인")
    if hits:
        cr = "\r" if lines[hits[0]].endswith("\r") else ""
        lines[hits[0]] = NEW_LABEL + URL + cr
    return "\n".join(lines)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()
    yt = base.get_service()
    base.assert_channel(yt)
    pls = yt.playlists().list(part="snippet,status", id=PLAYLIST_ID).execute().get("items", [])
    if len(pls) != 1 or pls[0]["snippet"]["title"] not in (OLD_TITLE, NEW_TITLE):
        raise SystemExit(f"[오류] 재생목록 {PLAYLIST_ID} 상태가 예상과 다릅니다.")
    pl = pls[0]
    BACKUP.mkdir(exist_ok=True)
    items = base.playlist_items(yt, PLAYLIST_ID)
    have = [it["contentDetails"]["videoId"] for it in items]
    print(f"[재생목록] {pl['snippet']['title']} → {NEW_TITLE} · 지금 {len(have)}개 {have}")
    if any(v not in ORDER for v in have) or have != [v for v in ORDER if v in have]:
        raise SystemExit(f"[오류] 재생목록에 예상 밖 영상이 있거나 순서가 다릅니다: {have}")
    # 쓰기 전에 설명 10개를 모두 조회·검사한다(중간에 멈춰 반쯤 반영되는 것 방지)
    plans = []
    for vid in DESC_IDS:
        video = base.get_video(yt, vid, "snippet")
        if video is None:
            raise SystemExit(f"[오류] {vid} 를 찾을 수 없습니다.")
        desc = video["snippet"]["description"]
        new = new_description(desc)
        if new != desc and (len(new.encode("utf-8")) >= 5000 or "<" in new or ">" in new):
            raise SystemExit(f"[오류] {vid} 새 설명 길이·문자 문제")
        plans.append((vid, video, desc, new))
    if a.apply:
        (BACKUP / "playlist_before.json").write_text(json.dumps({"playlist": pl, "items": have}, ensure_ascii=False, indent=2), encoding="utf-8")
        if pl["snippet"]["title"] != NEW_TITLE:
            snip = {"title": NEW_TITLE, "description": pl["snippet"].get("description", "")}
            if pl["snippet"].get("defaultLanguage"):
                snip["defaultLanguage"] = pl["snippet"]["defaultLanguage"]
            yt.playlists().update(part="snippet", body={"id": PLAYLIST_ID, "snippet": snip}).execute()
            print("[재생목록] 이름 바꿈")
    for pos, vid in enumerate(ORDER):
        if vid in have:
            continue
        print(f"[재생목록] 추가 예정 {vid} → 자리 {pos}")
        if a.apply:
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": PLAYLIST_ID, "position": pos,
                "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            have.insert(pos, vid)
    for vid, video, desc, new in plans:
        if new == desc:
            print(f"[설명] {vid} 바꿀 줄 없음({'이미 새 문구' if NEW_LABEL in desc else '재생목록 줄 없음'})")
            continue
        print(f"[설명] {vid} 재생목록 줄 → 「{NEW_LABEL.strip()}」")
        if a.apply:
            (BACKUP / f"{vid}.txt").write_text(desc, encoding="utf-8")
            yt.videos().update(part="snippet", body={"id": vid, "snippet": base.preserved_snippet(video, new)}).execute()
    if a.apply:
        final = [it["contentDetails"]["videoId"] for it in base.playlist_items(yt, PLAYLIST_ID)]
        title = yt.playlists().list(part="snippet", id=PLAYLIST_ID).execute()["items"][0]["snippet"]["title"]
        print(f"[확인] 이름={title} · 순서={final}")
        if final != ORDER or title != NEW_TITLE:
            print("[확인 필요] 순서나 이름이 예상과 다릅니다", file=sys.stderr)
            return 3
    else:
        print("[모드 확인] YouTube 쓰기 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
