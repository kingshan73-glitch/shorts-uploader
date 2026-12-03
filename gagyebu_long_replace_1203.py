#!/usr/bin/env python3
"""가계부 긴 영상 2~4편 1440p 교체와 5편 신규 업로드.

기본 실행은 로컬 파일과 YouTube 상태를 읽기만 하는 미리보기다.
실제 YouTube 쓰기는 --apply를 붙였을 때만 수행한다.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo


HERE = Path(__file__).resolve().parent
BASE = Path(r"D:\Claude\kinghama\life\outputs\promo_20261129")
MANAGE_TOKEN = HERE / "token_kingshan73_manage.json"
LOG_PATH = HERE / "long_replace_log_1203.csv"
BACKUP_DIR = HERE / "backup_long_replace_1203"
EXPECTED_CHANNEL = "@jongsoohan7966"
PLAYLIST_TITLE = "엑셀 가계부 무료 강좌 — 8편이면 1년 가계부 완성"  # 12-03 이름 변경(gagyebu_playlist_merge_1203.py)
BAD_PLAYLIST_ID = "PLWfPF486chFU"
KST = ZoneInfo("Asia/Seoul")
CHUNK_SIZE = 8 * 1024 * 1024

LONG_IDS = {
    1: "2Mm0AHqEvHo",
    2: "UHWeCYPYLzQ",
    3: "jE_lsd7A8KY",
    4: "TcgIxcoRo10",
}

EPISODES = {
    2: {
        "video": "ep2_항목별합계/1-완성/2편_항목별합계-07_1440p.mp4",
        "subtitle": "ep2_항목별합계/1-완성/2편_항목별합계-06_재점검반영.srt",
        "thumbnail": "ep2_항목별합계/1-완성/2편_항목별합계-06_재점검반영_썸네일-02.png",
        "metadata": "ep2_항목별합계/0-기획/유튜브_제목설명.md",
        "old_id": LONG_IDS[2],
        "shorts": (("EP03", "FCr6LvK33pA"), ("EP04", "yZGbcrYYecI")),
    },
    3: {
        "video": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-04_1440p.mp4",
        "subtitle": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-03_재점검반영.srt",
        "thumbnail": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-03_재점검반영_썸네일-02.png",
        "metadata": "ep3_다음달로잇기/0-기획/유튜브_제목설명.md",
        "old_id": LONG_IDS[3],
        "shorts": (("EP05", "JW0C4aHoRGw"),),
    },
    4: {
        "video": "ep4_통장맞추기/1-완성/4편_통장맞추기-03_1440p.mp4",
        "subtitle": "ep4_통장맞추기/1-완성/4편_통장맞추기-02_점검수정.srt",
        "thumbnail": "ep4_통장맞추기/1-완성/4편_통장맞추기-02_점검수정_썸네일-02.png",
        "metadata": "ep4_통장맞추기/0-기획/유튜브_제목설명.md",
        "old_id": LONG_IDS[4],
        "shorts": (("EP06", "xk-vw3x_foU"),),
    },
    5: {
        "video": "ep5_통장카드별합계/1-완성/5편_통장카드별합계-03_1440p.mp4",
        "subtitle": "ep5_통장카드별합계/1-완성/5편_통장카드별합계-02_표줄보임.srt",
        "thumbnail": "ep5_통장카드별합계/1-완성/5편_통장카드별합계-02_표줄보임_썸네일-02.png",
        "metadata": "ep5_통장카드별합계/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-14 19:00",
        "old_id": "",
        "shorts": (),
    },
    6: {
        "video": "ep6_할부자동계산/1-완성/6편_할부자동계산-03_1440p.mp4",
        "subtitle": "ep6_할부자동계산/1-완성/6편_할부자동계산-02_날짜칸.srt",
        "thumbnail": "ep6_할부자동계산/1-완성/6편_할부자동계산-02_날짜칸_썸네일.png",
        "metadata": "ep6_할부자동계산/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-16 19:00",
        "old_id": "",
        "shorts": (),
    },
    7: {
        "video": "ep7_이월과검산/1-완성/7편_이월과검산-05_1440p.mp4",
        "subtitle": "ep7_이월과검산/1-완성/7편_이월과검산-04_마무리수정.srt",
        "thumbnail": "ep7_이월과검산/1-완성/7편_이월과검산-04_마무리수정_썸네일.png",
        "metadata": "ep7_이월과검산/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-18 19:00",
        "old_id": "",
        "shorts": (),
    },
    8: {
        "video": "ep8_연간요약과서식/1-완성/8편_연간요약과서식-03_1440p.mp4",
        "subtitle": "ep8_연간요약과서식/1-완성/8편_연간요약과서식-02_점검수정.srt",
        "thumbnail": "ep8_연간요약과서식/1-완성/8편_연간요약과서식-02_점검수정_썸네일.png",
        "metadata": "ep8_연간요약과서식/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-23 19:00",
        "old_id": "",
        "shorts": (),
    },
}
NEW_EPS = (5, 6, 7, 8)  # 교체가 아니라 신규 업로드(재생목록 미추가)

LOG_FIELDS = (
    "timestamp", "ep", "old_id", "new_id", "file", "publishAt", "playlist_position",
    "backup", "upload", "thumbnail", "caption", "processing", "playlist", "delete",
    "long_links", "shorts_links", "links_verified", "error",
)
REPLACEMENT_STAGES = (
    "backup", "upload", "thumbnail", "caption", "processing", "playlist", "delete",
    "long_links", "shorts_links", "links_verified",
)
EP5_STAGES = ("upload", "thumbnail", "caption")


class QuotaStop(RuntimeError):
    """YouTube 일일 할당량 초과로 체크포인트를 남기고 멈출 때 사용한다."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="가계부 긴 영상 2~4편 1440p 교체 + 5편 업로드 (기본: 읽기 전용 미리보기)"
    )
    parser.add_argument("--eps", default="2,3,4,5", help="쉼표 구분 편 번호(기본 2,3,4,5)")
    parser.add_argument("--apply", action="store_true", help="실제 YouTube 쓰기 수행")
    parser.add_argument(
        "--processing-timeout", type=int, default=3600,
        help="2~4편 업로드 처리 완료 대기 초(기본 3600)",
    )
    return parser.parse_args()


def parse_eps(raw: str) -> list[int]:
    try:
        eps = [int(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise SystemExit(f"[오류] --eps 형식이 잘못됐습니다: {raw}") from exc
    if not eps or len(set(eps)) != len(eps) or any(ep not in EPISODES for ep in eps):
        raise SystemExit("[오류] --eps는 중복 없는 2,3,4,5 중 하나 이상이어야 합니다.")
    return eps


def episode_paths(ep: int) -> dict[str, Path]:
    item = EPISODES[ep]
    return {name: BASE / str(item[name]) for name in ("video", "subtitle", "thumbnail", "metadata")}


def probe_resolution(path: Path) -> tuple[int, int] | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    result = subprocess.run(
        [
            ffprobe, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(path),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe 실패({result.returncode}): {result.stderr.strip()}")
    match = re.fullmatch(r"(\d+)x(\d+)", result.stdout.strip())
    if not match:
        raise RuntimeError(f"ffprobe 해상도 출력을 해석하지 못했습니다: {result.stdout.strip()!r}")
    return int(match.group(1)), int(match.group(2))


def inspect_local_files(eps: list[int], apply: bool) -> None:
    errors: list[str] = []
    for ep in eps:
        paths = episode_paths(ep)
        print(f"[EP{ep}] 로컬 입력")
        for kind in ("video", "subtitle", "thumbnail", "metadata"):
            path = paths[kind]
            if path.is_file():
                print(f"  {kind}: 있음 ({path.stat().st_size:,} bytes) {path}")
            else:
                print(f"  {kind}: 없음 {path}")
                errors.append(f"EP{ep} {kind}: {path}")
        if paths["video"].is_file():
            try:
                resolution = probe_resolution(paths["video"])
            except RuntimeError as exc:
                print(f"  해상도: 확인 실패 ({exc})")
                if apply:
                    errors.append(f"EP{ep} 해상도 확인 실패: {exc}")
            else:
                if resolution is None:
                    print("  해상도: ffprobe 없음 — 파일 크기만 확인")
                else:
                    print(f"  해상도: {resolution[0]}x{resolution[1]}")
                    if resolution != (2560, 1440):
                        errors.append(f"EP{ep} 영상이 2560x1440이 아닙니다: {resolution[0]}x{resolution[1]}")
        if paths["subtitle"].is_file() and paths["subtitle"].read_bytes()[:3] != b"\xef\xbb\xbf":
            errors.append(f"EP{ep} 자막이 UTF-8 BOM이 아닙니다: {paths['subtitle']}")
    if apply and errors:
        raise SystemExit("[오류] 적용 전 입력 검사 실패:\n  - " + "\n  - ".join(errors))


def parse_metadata(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8-sig")

    def section(name: str) -> str:
        match = re.search(rf"(?ms)^## {re.escape(name)}\s*\n(.*?)(?=^## |\Z)", text)
        if not match:
            raise RuntimeError(f"{path}: '## {name}' 절이 없습니다.")
        return match.group(1).strip()

    title = section("제목")
    description = section("설명")
    tags = [tag.strip() for tag in section("태그").split(",") if tag.strip()]
    if len(title) > 100:
        raise RuntimeError(f"{path}: 제목이 100자를 넘습니다({len(title)}자).")
    if len(description) > 5000:
        raise RuntimeError(f"{path}: 설명이 5000자를 넘습니다({len(description)}자).")
    if len(",".join(tags)) > 500:
        raise RuntimeError(f"{path}: 태그 합이 500자를 넘습니다.")
    return {"title": title, "description": description, "tags": tags}


def publish_at_utc(ep: int) -> str:
    local = dt.datetime.strptime(str(EPISODES[ep]["publish_kst"]), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    return local.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_states() -> dict[int, dict[str, str]]:
    latest: dict[int, dict[str, str]] = {}
    if not LOG_PATH.is_file():
        return latest
    with LOG_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                ep = int(row.get("ep", ""))
            except ValueError:
                continue
            latest[ep] = {field: row.get(field, "") for field in LOG_FIELDS}
    return latest


def fresh_state(ep: int) -> dict[str, str]:
    state = {field: "" for field in LOG_FIELDS}
    state.update({
        "ep": str(ep), "old_id": str(EPISODES[ep]["old_id"]),
        "file": str(episode_paths(ep)["video"]),
    })
    return state


def checkpoint(state: dict[str, str]) -> None:
    state["timestamp"] = dt.datetime.now(dt.timezone.utc).isoformat()
    new_file = not LOG_PATH.exists()
    with LOG_PATH.open("a", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerow(state)


def get_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials.from_authorized_user_file(str(MANAGE_TOKEN))
    return build("youtube", "v3", credentials=credentials)


def list_all(request_factory) -> list[dict]:
    result: list[dict] = []
    token = None
    while True:
        response = request_factory(token).execute()
        result.extend(response.get("items", []))
        token = response.get("nextPageToken")
        if not token:
            return result


def assert_channel(youtube) -> str:
    items = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
    if len(items) != 1:
        raise RuntimeError(f"관리 토큰 채널 조회 결과가 1개가 아닙니다: {len(items)}개")
    actual = items[0]["snippet"].get("customUrl")
    if actual != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널 불일치: 기대 {EXPECTED_CHANNEL}, 실제 {actual}")
    print(f"[채널 확인] {actual}")
    return items[0]["id"]


def get_video(youtube, video_id: str, parts: str = "snippet,status") -> dict | None:
    items = youtube.videos().list(part=parts, id=video_id).execute().get("items", [])
    return items[0] if items else None


def assert_scheduled_private(ep: int, video: dict) -> None:
    status = video.get("status", {})
    if status.get("privacyStatus") != "private" or not status.get("publishAt"):
        raise RuntimeError(
            f"EP{ep} 옛 영상이 예약 비공개 상태가 아닙니다: "
            f"privacyStatus={status.get('privacyStatus')}, publishAt={status.get('publishAt', '')}"
        )


def find_playlist(youtube) -> dict:
    matches = [
        item for item in list_all(lambda token: youtube.playlists().list(
            part="snippet,status", mine=True, maxResults=50, pageToken=token,
        ))
        if item.get("snippet", {}).get("title") == PLAYLIST_TITLE
    ]
    if len(matches) != 1:
        raise RuntimeError(f"대상 재생목록이 {len(matches)}개입니다: {PLAYLIST_TITLE}")
    return matches[0]


def playlist_items(youtube, playlist_id: str) -> list[dict]:
    return list_all(lambda token: youtube.playlistItems().list(
        part="snippet,contentDetails", playlistId=playlist_id, maxResults=50, pageToken=token,
    ))


def playlist_position(youtube, playlist_id: str, video_id: str) -> int:
    matches = [
        item for item in playlist_items(youtube, playlist_id)
        if item.get("contentDetails", {}).get("videoId") == video_id
    ]
    if len(matches) != 1:
        raise RuntimeError(f"재생목록에서 {video_id} 항목이 {len(matches)}개입니다.")
    return int(matches[0]["snippet"]["position"])


def replace_playlist_item(youtube, playlist_id: str, old_id: str, new_id: str) -> int:
    items = playlist_items(youtube, playlist_id)
    old_items = [item for item in items if item.get("contentDetails", {}).get("videoId") == old_id]
    new_items = [item for item in items if item.get("contentDetails", {}).get("videoId") == new_id]
    if len(old_items) > 1 or len(new_items) > 1:
        raise RuntimeError("재생목록에 옛 영상 또는 새 영상이 중복되어 있습니다.")
    if new_items:
        position = int(new_items[0]["snippet"]["position"])
    else:
        if not old_items:
            raise RuntimeError("재생목록에 옛 영상과 새 영상이 모두 없습니다.")
        position = int(old_items[0]["snippet"]["position"])
        youtube.playlistItems().insert(
            part="snippet",
            body={"snippet": {
                "playlistId": playlist_id,
                "position": position,
                "resourceId": {"kind": "youtube#video", "videoId": new_id},
            }},
        ).execute()
        items = playlist_items(youtube, playlist_id)
        old_items = [item for item in items if item.get("contentDetails", {}).get("videoId") == old_id]
    for item in old_items:
        youtube.playlistItems().delete(id=item["id"]).execute()
    last_error = ""
    for attempt in range(6):
        current = playlist_items(youtube, playlist_id)
        old_matches = [item for item in current if item.get("contentDetails", {}).get("videoId") == old_id]
        new_matches = [item for item in current if item.get("contentDetails", {}).get("videoId") == new_id]
        if len(old_matches) == 0 and len(new_matches) == 1:
            actual = int(new_matches[0]["snippet"]["position"])
            if actual == position:
                return position
            last_error = f"위치 불일치: 기대 {position}, 실제 {actual}"
        else:
            last_error = f"옛 항목 {len(old_matches)}개, 새 항목 {len(new_matches)}개"
        if attempt < 5:
            time.sleep(5)
    raise RuntimeError(f"재생목록 교체 반영 확인 실패: {last_error}")


def backup_payload(video: dict) -> dict:
    snippet = video.get("snippet", {})
    status = video.get("status", {})
    return {
        "id": video["id"],
        "snippet": {
            key: snippet[key]
            for key in (
                "title", "description", "tags", "categoryId", "defaultLanguage",
                "defaultAudioLanguage", "channelId",
            )
            if key in snippet
        },
        "status": {
            key: status[key]
            for key in (
                "privacyStatus", "publishAt", "selfDeclaredMadeForKids",
                "madeForKids", "containsSyntheticMedia", "license", "embeddable", "publicStatsViewable",
            )
            if key in status
        },
        "backedUpAt": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def save_backup(video: dict) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    path = BACKUP_DIR / f"{video['id']}.json"
    if not path.exists():
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(backup_payload(video), handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    return path


def make_replacement_body(video: dict) -> dict:
    snippet = video["snippet"]
    status = video["status"]
    new_snippet = {
        key: snippet[key]
        for key in (
            "title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage",
        )
        if key in snippet
    }
    new_status = {
        key: status[key]
        for key in (
            "privacyStatus", "publishAt", "selfDeclaredMadeForKids", "containsSyntheticMedia",
            "license", "embeddable", "publicStatsViewable",
        )
        if key in status
    }
    new_status["privacyStatus"] = "private"
    if "selfDeclaredMadeForKids" not in new_status and "madeForKids" in status:
        new_status["selfDeclaredMadeForKids"] = status["madeForKids"]
    return {"snippet": new_snippet, "status": new_status}


def prepare_ep5_description(description: str, playlist_id: str) -> tuple[str, bool]:
    bad_url = f"https://www.youtube.com/playlist?list={BAD_PLAYLIST_ID}"
    good_url = f"https://www.youtube.com/playlist?list={playlist_id}"
    count = description.count(bad_url)
    if count == 1:
        return description.replace(bad_url, good_url), True
    if count == 0 and good_url in description:
        return description, False
    raise RuntimeError(f"5편 설명의 잘린 재생목록 URL이 정확히 1개가 아닙니다: {count}개")


def make_ep5_body(metadata: dict[str, object], playlist_id: str, ep: int = 5) -> tuple[dict, bool]:
    description, changed = prepare_ep5_description(str(metadata["description"]), playlist_id)
    return {
        "snippet": {
            "title": metadata["title"], "description": description, "tags": metadata["tags"],
            "categoryId": "27", "defaultLanguage": "ko", "defaultAudioLanguage": "ko",
        },
        "status": {
            "privacyStatus": "private", "publishAt": publish_at_utc(ep),
            "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
        },
    }, changed


def upload_video(youtube, path: Path, body: dict) -> str:
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(path), chunksize=CHUNK_SIZE, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  업로드 {int(status.progress() * 100)}%")
    return response["id"]


def set_thumbnail(youtube, ep: int, video_id: str) -> None:
    from googleapiclient.http import MediaFileUpload

    path = episode_paths(ep)["thumbnail"]
    youtube.thumbnails().set(
        videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/png")
    ).execute()


def insert_caption(youtube, ep: int, video_id: str) -> None:
    from googleapiclient.http import MediaFileUpload

    path = episode_paths(ep)["subtitle"]
    youtube.captions().insert(
        part="snippet",
        body={"snippet": {
            "videoId": video_id, "language": "ko", "name": "한국어", "isDraft": False,
        }},
        media_body=MediaFileUpload(str(path), mimetype="application/octet-stream"),
    ).execute()


def wait_until_processed(youtube, video_id: str, timeout: int) -> None:
    deadline = time.monotonic() + timeout
    while True:
        video = get_video(youtube, video_id, "status,processingDetails")
        if video is None:
            state = "조회 안 됨"
        else:
            upload_status = video.get("status", {}).get("uploadStatus")
            processing_status = video.get("processingDetails", {}).get("processingStatus")
            state = f"uploadStatus={upload_status}, processingStatus={processing_status}"
            print(f"[처리 확인] {video_id}: {state}")
            if upload_status == "processed" or processing_status == "succeeded":
                return
            if upload_status in {"failed", "rejected", "deleted"} or processing_status in {"failed", "terminated"}:
                raise RuntimeError(f"새 영상 처리 실패: {state}")
        if time.monotonic() >= deadline:
            raise RuntimeError(f"새 영상 처리 완료를 {timeout}초 안에 확인하지 못했습니다: {state}")
        time.sleep(10)


def preserved_snippet(video: dict, description: str) -> dict:
    old = video["snippet"]
    snippet = {"title": old["title"], "description": description, "categoryId": old["categoryId"]}
    for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):
        if key in old:
            snippet[key] = old[key]
    return snippet


def current_long_ids(states: dict[int, dict[str, str]]) -> dict[int, str]:
    result = dict(LONG_IDS)
    for ep in (2, 3, 4):
        state = states.get(ep)
        if state and state.get("delete") == "ok" and state.get("new_id"):
            result[ep] = state["new_id"]
    return result


def replace_description_id(
    youtube, channel_id: str, video_id: str, old_id: str, new_id: str, label: str,
) -> str:
    video = get_video(youtube, video_id, "snippet")
    if video is None:
        raise RuntimeError(f"{label} 영상을 조회하지 못했습니다: {video_id}")
    if video["snippet"].get("channelId") != channel_id:
        raise RuntimeError(f"{label} 영상이 대상 채널 소유가 아닙니다: {video_id}")
    description = video["snippet"].get("description", "")
    old_count = description.count(old_id)
    new_count = description.count(new_id)
    if old_count == 0:
        if new_count:
            print(f"[{label}] 링크 이미 갱신됨")
            return "already"
        raise RuntimeError(f"{label} 설명에 옛 ID와 새 ID가 모두 없습니다.")
    save_backup(video)
    changed = description.replace(old_id, new_id)
    youtube.videos().update(
        part="snippet", body={"id": video_id, "snippet": preserved_snippet(video, changed)}
    ).execute()
    print(f"[{label}] 설명 링크 {old_count}개 갱신")
    return "updated"


def update_links_for_replacement(
    youtube, channel_id: str, ep: int, state: dict[str, str], states: dict[int, dict[str, str]],
) -> None:
    old_id = state["old_id"]
    new_id = state["new_id"]
    if state.get("long_links") != "ok":
        for target_ep, target_id in current_long_ids(states).items():
            replace_description_id(
                youtube, channel_id, target_id, old_id, new_id, f"긴 영상 {target_ep}편"
            )
        state["long_links"] = "ok"
        checkpoint(state)
    if state.get("shorts_links") != "ok":
        for label, short_id in EPISODES[ep]["shorts"]:
            replace_description_id(youtube, channel_id, short_id, old_id, new_id, str(label))
        state["shorts_links"] = "ok"
        checkpoint(state)


def verify_completed_links(youtube, states: dict[int, dict[str, str]]) -> None:
    completed = {
        ep: state for ep, state in states.items()
        if ep in (2, 3, 4) and state.get("delete") == "ok" and state.get("new_id")
    }
    if not completed:
        return
    targets = current_long_ids(states)
    descriptions: dict[str, str] = {}
    for target_ep, target_id in targets.items():
        video = get_video(youtube, target_id, "snippet")
        if video is None:
            raise RuntimeError(f"최종 확인: 긴 영상 {target_ep}편을 조회하지 못했습니다: {target_id}")
        descriptions[f"긴 영상 {target_ep}편"] = video["snippet"].get("description", "")
    for ep, state in completed.items():
        own_short_labels: list[str] = []
        for label, short_id in EPISODES[ep]["shorts"]:
            video = get_video(youtube, short_id, "snippet")
            if video is None:
                raise RuntimeError(f"최종 확인: {label}을 조회하지 못했습니다: {short_id}")
            descriptions[str(label)] = video["snippet"].get("description", "")
            own_short_labels.append(str(label))
        for label, description in descriptions.items():
            if state["old_id"] in description:
                raise RuntimeError(f"최종 확인: {label} 설명에 옛 ID {state['old_id']}가 남았습니다.")
        required_labels = [f"긴 영상 {target_ep}편" for target_ep in targets] + own_short_labels
        missing_new = [label for label in required_labels if state["new_id"] not in descriptions[label]]
        if missing_new:
            raise RuntimeError(
                f"최종 확인: 다음 설명에 EP{ep} 새 ID {state['new_id']}가 없습니다: {missing_new}"
            )
        state["links_verified"] = "ok"
        state["error"] = ""
        checkpoint(state)
    print(f"[링크 최종 확인] 교체 완료 {len(completed)}편의 옛 ID가 대상 설명에 남지 않았습니다.")


def is_quota_exceeded(exc: BaseException) -> bool:
    content = getattr(exc, "content", b"")
    if isinstance(content, bytes):
        content = content.decode("utf-8", errors="replace")
    text = f"{exc} {content}"
    return any(reason in text for reason in ("quotaExceeded", "dailyLimitExceeded", "uploadLimitExceeded"))


def remaining_stages(ep: int, state: dict[str, str]) -> list[str]:
    stages = EP5_STAGES if ep in NEW_EPS else REPLACEMENT_STAGES
    return [stage for stage in stages if state.get(stage) != "ok"]


def run_preview(youtube, channel_id: str, eps: list[int], states: dict[int, dict[str, str]]) -> None:
    playlist = find_playlist(youtube)
    playlist_id = playlist["id"]
    print(f"[재생목록] {PLAYLIST_TITLE}: {playlist_id}")
    for ep in eps:
        state = states.get(ep, fresh_state(ep))
        if ep in NEW_EPS:
            metadata_path = episode_paths(ep)["metadata"]
            if metadata_path.is_file():
                metadata = parse_metadata(metadata_path)
                _, changed = prepare_ep5_description(str(metadata["description"]), playlist_id)
                print(
                    f"[미리보기] EP{ep} 신규 업로드, publishAt={publish_at_utc(ep)}, "
                    f"재생목록 추가=안 함, 설명 재생목록 ID 교정={'예' if changed else '이미 완료'}"
                )
            else:
                print(f"[미리보기] EP{ep} 메타데이터 없음 — 온라인 계획만 표시")
            print(f"  남은 단계: {remaining_stages(ep, state)}")
            continue
        old_id = str(EPISODES[ep]["old_id"])
        if state.get("delete") == "ok" and state.get("new_id"):
            print(f"[미리보기] EP{ep} 교체 완료 체크포인트: old={old_id}, new={state['new_id']}")
            print(f"  남은 단계: {remaining_stages(ep, state)}")
            continue
        video = get_video(youtube, old_id)
        if video is None:
            raise RuntimeError(f"EP{ep} 옛 영상을 조회하지 못했습니다: {old_id}")
        assert_scheduled_private(ep, video)
        position = playlist_position(youtube, playlist_id, old_id)
        print(
            f"[미리보기] EP{ep} old={old_id}, publishAt={video['status'].get('publishAt', '')}, "
            f"playlist_position={position}, file={episode_paths(ep)['video']}"
        )
        print("  예정: 백업 → 업로드 → 썸네일 → 자막 → 처리 완료 → 같은 자리 교체 → 옛 영상 삭제 → 설명 링크 갱신")
        print(f"  짝 쇼츠: {', '.join(str(label) for label, _ in EPISODES[ep]['shorts'])}")
        print(f"  남은 단계: {remaining_stages(ep, state)}")
    print("[모드 확인] YouTube 쓰기 0")
    del channel_id  # 채널 소유 확인이 성공했다는 사실만 필요


def run_replacement(
    youtube, channel_id: str, playlist_id: str, ep: int,
    state: dict[str, str], states: dict[int, dict[str, str]], timeout: int,
) -> None:
    old_id = str(EPISODES[ep]["old_id"])
    state["old_id"] = old_id
    state["file"] = str(episode_paths(ep)["video"])
    state["error"] = ""
    video = None
    try:
        if state.get("delete") != "ok":
            video = get_video(youtube, old_id)
            if video is None:
                raise RuntimeError("옛 영상을 조회하지 못했고 삭제 완료 체크포인트도 없습니다.")
            assert_scheduled_private(ep, video)
            state["publishAt"] = video["status"].get("publishAt", "")
            if state.get("backup") != "ok":
                path = save_backup(video)
                state["backup"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 백업: {path}")
            if state.get("upload") != "ok" or not state.get("new_id"):
                print(f"[EP{ep}] 1440p 업로드 시작")
                state["new_id"] = upload_video(youtube, episode_paths(ep)["video"], make_replacement_body(video))
                state["upload"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 업로드 완료: {state['new_id']}")
            if state.get("thumbnail") != "ok":
                set_thumbnail(youtube, ep, state["new_id"])
                state["thumbnail"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 썸네일 완료")
            if state.get("caption") != "ok":
                insert_caption(youtube, ep, state["new_id"])
                state["caption"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 자막 완료")
            if state.get("processing") != "ok":
                wait_until_processed(youtube, state["new_id"], timeout)
                state["processing"] = "ok"
                checkpoint(state)
            if state.get("playlist") != "ok":
                position = replace_playlist_item(youtube, playlist_id, old_id, state["new_id"])
                state["playlist_position"] = str(position)
                state["playlist"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 재생목록 position={position} 교체 완료")
            if state.get("delete") != "ok":
                youtube.videos().delete(id=old_id).execute()
                state["delete"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 옛 영상 삭제 완료: {old_id}")
        update_links_for_replacement(youtube, channel_id, ep, state, states)
    except Exception as exc:
        state["error"] = "quotaExceeded" if is_quota_exceeded(exc) else f"{type(exc).__name__}: {exc}"
        checkpoint(state)
        print(f"[중단] EP{ep}: {state['error']}", file=sys.stderr)
        print(f"[완료 단계] {[s for s in REPLACEMENT_STAGES if state.get(s) == 'ok']}", file=sys.stderr)
        print(f"[남은 단계] {remaining_stages(ep, state)}", file=sys.stderr)
        if is_quota_exceeded(exc):
            raise QuotaStop("YouTube 할당량 초과") from exc
        raise


def run_ep5(youtube, playlist_id: str, state: dict[str, str], ep: int = 5) -> None:
    state["file"] = str(episode_paths(ep)["video"])
    state["publishAt"] = publish_at_utc(ep)
    state["error"] = ""
    try:
        metadata = parse_metadata(episode_paths(ep)["metadata"])
        body, changed = make_ep5_body(metadata, playlist_id, ep)
        if changed:
            print(f"[EP{ep}] 설명 재생목록 ID 교정: {BAD_PLAYLIST_ID} → {playlist_id}")
        if state.get("upload") != "ok" or not state.get("new_id"):
            print(f"[EP{ep}] 1440p 신규 업로드 시작")
            state["new_id"] = upload_video(youtube, episode_paths(ep)["video"], body)
            state["upload"] = "ok"
            checkpoint(state)
            print(f"[EP{ep}] 업로드 완료: {state['new_id']}")
        if state.get("thumbnail") != "ok":
            set_thumbnail(youtube, ep, state["new_id"])
            state["thumbnail"] = "ok"
            checkpoint(state)
            print(f"[EP{ep}] 썸네일 완료")
        if state.get("caption") != "ok":
            insert_caption(youtube, ep, state["new_id"])
            state["caption"] = "ok"
            checkpoint(state)
            print(f"[EP{ep}] 자막 완료 (재생목록에는 추가하지 않음)")
    except Exception as exc:
        state["error"] = "quotaExceeded" if is_quota_exceeded(exc) else f"{type(exc).__name__}: {exc}"
        checkpoint(state)
        print(f"[중단] EP{ep}: {state['error']}", file=sys.stderr)
        print(f"[남은 단계] {remaining_stages(ep, state)}", file=sys.stderr)
        if is_quota_exceeded(exc):
            raise QuotaStop("YouTube 할당량 초과") from exc
        raise


def run_apply(youtube, channel_id: str, eps: list[int], states: dict[int, dict[str, str]], timeout: int) -> None:
    playlist = find_playlist(youtube)
    playlist_id = playlist["id"]
    print(f"[재생목록] {PLAYLIST_TITLE}: {playlist_id}")
    for ep in eps:
        state = states.setdefault(ep, fresh_state(ep))
        expected_old = str(EPISODES[ep]["old_id"])
        if state.get("old_id", expected_old) not in ("", expected_old):
            raise RuntimeError(f"EP{ep} 체크포인트 old_id가 코드와 다릅니다: {state.get('old_id')}")
        if ep in NEW_EPS:
            run_ep5(youtube, playlist_id, state, ep)
        else:
            run_replacement(youtube, channel_id, playlist_id, ep, state, states, timeout)
    verify_completed_links(youtube, states)


def print_quota_estimate(eps: list[int]) -> None:
    print("[할당량 추정] 읽기·처리 폴링 제외, 설명에 실제 옛 ID가 있어 update한다고 가정")
    for ep in eps:
        if ep in NEW_EPS:
            print(f"  EP{ep}: 약 2,050 units (videos.insert 1600 + thumbnail 50 + caption 400)")
        else:
            shorts_units = 50 * len(EPISODES[ep]["shorts"])
            total = 1600 + 50 + 400 + 50 + 50 + 50 + 200 + shorts_units
            print(
                f"  EP{ep}: 약 {total:,} units (업로드·썸네일·자막 2050 + "
                f"재생목록 삽입/삭제 100 + 영상 삭제 50 + 긴 영상 설명 200 + 쇼츠 설명 {shorts_units})"
            )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = parse_args()
    eps = parse_eps(args.eps)
    if args.processing_timeout < 0:
        raise SystemExit("[오류] --processing-timeout은 0 이상이어야 합니다.")
    print(f"[모드] {'적용' if args.apply else '미리보기(YouTube 쓰기 없음)'}")
    inspect_local_files(eps, args.apply)
    print_quota_estimate(eps)
    states = load_states()
    youtube = get_service()
    channel_id = assert_channel(youtube)
    if args.apply:
        run_apply(youtube, channel_id, eps, states, args.processing_timeout)
    else:
        run_preview(youtube, channel_id, eps, states)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except QuotaStop:
        print("[할당량 초과] 체크포인트를 남겼습니다. 다음 할당량 주기에 같은 명령을 다시 실행하세요.", file=sys.stderr)
        raise SystemExit(75)
    except KeyboardInterrupt:
        print("\n[중단] 사용자 취소", file=sys.stderr)
        raise SystemExit(130)
