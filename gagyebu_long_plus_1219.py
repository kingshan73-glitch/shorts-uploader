#!/usr/bin/env python3
"""가계부 긴 영상 플러스 편 예약 업로드(1회용): 업로드 → 썸네일 → 자막 → 재생목록 끝에 추가 → 재생목록 이름 변경.

기본 실행은 읽기만 한다. 실제 쓰기는 --apply. 끝난 단계는 STATE 에 남아 다시 돌려도 중복 업로드하지 않는다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time

import gagyebu_long_upload_1202 as base

D = "ep9_플러스_추가기능4가지"
EP = 9
base.EPISODES[EP] = {
    "video": f"{D}/1-완성/플러스편_추가기능4가지-03_1440p.mp4",
    "subtitle": f"{D}/1-완성/플러스편_추가기능4가지-02.srt",
    "thumbnail": f"{D}/1-완성/플러스편_추가기능4가지-02_썸네일.png",
    "metadata": f"{D}/0-기획/유튜브_제목설명.md",
    "publish_kst": "2026-12-22 19:00",
    "shorts": (),
}
PLAYLIST = "PLWfPF486chFU"
OLD_TITLE = "엑셀 가계부 무료 강좌 — 8편이면 1년 가계부 완성"
NEW_TITLE = OLD_TITLE + " + 플러스 편"
STATE = base.HERE / "long_plus_state_1219.json"


def save(state: dict) -> None:
    tmp = STATE.with_suffix(".tmp")
    tmp.write_bytes(json.dumps(state, ensure_ascii=False, indent=1).encode("utf-8"))
    os.replace(tmp, STATE)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    apply = "--apply" in sys.argv[1:]
    paths = base.episode_paths(EP)
    for path in paths.values():
        if not path.is_file():
            raise SystemExit(f"[오류] 파일 없음: {path}")
    if paths["subtitle"].read_bytes()[:3] != b"\xef\xbb\xbf" or paths["thumbnail"].stat().st_size > 2_000_000:
        raise SystemExit("[오류] 자막 BOM 또는 썸네일 2MB 제한")
    meta = base.parse_metadata(paths["metadata"])
    if "확인 필요" in meta["description"] or any(c in meta["title"] + meta["description"] for c in "<>"):
        raise SystemExit("[오류] 제목·설명에 확인 필요 표시나 < > 가 있습니다")
    when = base.publish_at_utc(EP)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}
    left = dt.datetime.fromisoformat(when.replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)
    if not state.get("video_id") and left < dt.timedelta(hours=2):  # 업로드 중 공개 시각이 지나지 않게 여유를 둔다
        raise SystemExit("[오류] 공개 시각까지 2시간이 안 남았습니다")

    yt = base.get_service()
    channel_id = base.assert_channel(yt)
    pl = yt.playlists().list(part="snippet,status,localizations", id=PLAYLIST).execute()["items"][0]
    title = pl["snippet"]["title"]
    if pl["snippet"]["channelId"] != channel_id or title not in (OLD_TITLE, NEW_TITLE) or pl.get("localizations"):
        raise SystemExit(f"[오류] 재생목록 상태가 예상과 다릅니다: {title}")
    items = base.playlist_items(yt, PLAYLIST)
    print(f"[계획] {meta['title']}\n  설명 {len(meta['description'])}자 · 태그 {meta['tag_chars']}자 · 공개 {when}\n"
          f"  재생목록 {len(items)}개 뒤에 추가, 이름: {title} → {NEW_TITLE}\n  완료 단계: {state}")
    if not apply:
        print("[미리보기] 쓰기 0")
        return 0

    if not state.get("video_id"):
        # 응답을 못 받고 끊긴 업로드가 채널에 남았는지 본다(최근 올린 50개의 제목)
        uploads = yt.channels().list(part="contentDetails", id=channel_id).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        recent = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50).execute()["items"]
        if any(i["snippet"]["title"] == meta["title"] for i in recent):
            raise SystemExit("[중단] 같은 제목의 영상이 이미 채널에 있습니다 — 확인 필요")
        state["video_id"] = base.upload_video(yt, EP, meta)
        save(state)
    vid = state["video_id"]
    print("[영상]", vid)

    def add_to_playlist() -> None:
        now = base.playlist_items(yt, PLAYLIST)
        if any(i["contentDetails"]["videoId"] == vid for i in now):
            return
        yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": PLAYLIST, "position": len(now),
            "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()

    def rename() -> None:
        if title == NEW_TITLE:
            return
        cur = yt.playlists().list(part="snippet", id=PLAYLIST).execute()["items"][0]["snippet"]
        if cur["title"] != OLD_TITLE:
            raise SystemExit(f"[중단] 재생목록 이름이 그사이 바뀌었습니다: {cur['title']}")
        snippet = {"title": NEW_TITLE, "description": cur.get("description", "")}
        if "defaultLanguage" in cur:
            snippet["defaultLanguage"] = cur["defaultLanguage"]
        yt.playlists().update(part="snippet", body={"id": PLAYLIST, "snippet": snippet}).execute()

    def caption() -> None:
        have = yt.captions().list(part="snippet", videoId=vid).execute().get("items", [])
        if not any(c["snippet"]["language"] == "ko" and c["snippet"]["trackKind"] == "standard" for c in have):
            base.insert_caption(yt, EP, vid)
        for _ in range(12):
            have = yt.captions().list(part="snippet", videoId=vid).execute().get("items", [])
            if any(c["snippet"]["language"] == "ko" and c["snippet"]["trackKind"] == "standard"
                   and c["snippet"]["status"] == "serving" for c in have):
                return
            time.sleep(5)
        raise SystemExit("[중단] 자막이 1분 안에 serving 이 되지 않았습니다 — 다시 실행하면 이어서 확인")

    for name, step in (("thumbnail", lambda: base.set_thumbnail(yt, EP, vid)), ("caption", caption),
                       ("playlist", add_to_playlist), ("rename", rename)):
        if not state.get(name):
            step()
            state[name] = True
            save(state)
            print("[완료]", name)
    return 0


if __name__ == "__main__":
    lock = STATE.with_suffix(".lock")
    os.close(os.open(lock, os.O_CREAT | os.O_EXCL))  # 이미 있으면 다른 실행 중 — FileExistsError 로 멈춘다
    try:
        raise SystemExit(main())
    finally:
        lock.unlink()
