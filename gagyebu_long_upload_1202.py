#!/usr/bin/env python3
"""가계부 긴 영상 1~4편 업로드와 짝 쇼츠 설명 연결.

기본 실행은 로컬 파일과 메타데이터만 검사해 작업 계획을 보여 준다.
실제 YouTube 쓰기는 --apply를 붙였을 때만 수행한다.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo


HERE = Path(__file__).resolve().parent
BASE = Path(r"D:\Claude\kinghama\life\outputs\promo_20261129")
MANAGE_TOKEN = HERE / "token_kingshan73_manage.json"
LOG_PATH = HERE / "long_upload_log_1202.csv"
BACKUP_DIR = HERE / "backup_long_1202"
EXPECTED_CHANNEL = "@jongsoohan7966"
PLAYLIST_TITLE = "엑셀 가계부 무료 강좌 — 엑셀 기초 4편"
KST = ZoneInfo("Asia/Seoul")
CHUNK_SIZE = 8 * 1024 * 1024

EPISODES = {
    1: {
        "video": "ep1_시범/1-완성/1편_표만들고합계내기-10_재점검반영.mp4",
        "subtitle": "ep1_시범/1-완성/1편_표만들고합계내기-10_재점검반영.srt",
        "thumbnail": "ep1_시범/1-완성/1편_표만들고합계내기-10_재점검반영_썸네일.png",
        "metadata": "ep1_시범/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-02 19:00",
        "shorts": (("EP01", "FP97Jei4MaQ"), ("EP02", "dOAT9DV78qs")),
    },
    2: {
        "video": "ep2_항목별합계/1-완성/2편_항목별합계-06_재점검반영.mp4",
        "subtitle": "ep2_항목별합계/1-완성/2편_항목별합계-06_재점검반영.srt",
        "thumbnail": "ep2_항목별합계/1-완성/2편_항목별합계-06_재점검반영_썸네일-02.png",
        "metadata": "ep2_항목별합계/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-04 19:00",
        "shorts": (("EP03", "FCr6LvK33pA"), ("EP04", "yZGbcrYYecI")),
    },
    3: {
        "video": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-03_재점검반영.mp4",
        "subtitle": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-03_재점검반영.srt",
        "thumbnail": "ep3_다음달로잇기/1-완성/3편_다음달로잇기-03_재점검반영_썸네일-02.png",
        "metadata": "ep3_다음달로잇기/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-09 19:00",
        "shorts": (("EP05", "JW0C4aHoRGw"),),
    },
    4: {
        "video": "ep4_통장맞추기/1-완성/4편_통장맞추기-02_점검수정.mp4",
        "subtitle": "ep4_통장맞추기/1-완성/4편_통장맞추기-02_점검수정.srt",
        "thumbnail": "ep4_통장맞추기/1-완성/4편_통장맞추기-02_점검수정_썸네일-02.png",
        "metadata": "ep4_통장맞추기/0-기획/유튜브_제목설명.md",
        "publish_kst": "2026-12-11 19:00",
        "shorts": (("EP06", "xk-vw3x_foU"),),
    },
}

LOG_FIELDS = (
    "timestamp", "kind", "key", "ep", "video_id", "publish_at",
    "upload", "thumbnail", "caption", "playlist", "links", "shorts", "error",
)
EP_STAGES = ("upload", "thumbnail", "caption", "playlist", "links")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="가계부 긴 영상 1~4편 업로드")
    parser.add_argument("--eps", default="1,2,3,4", help="쉼표 구분 편 번호(기본 1,2,3,4)")
    parser.add_argument("--apply", action="store_true", help="실제 YouTube 쓰기 수행")
    parser.add_argument("--shorts", action="store_true", help="짝 쇼츠 6개 설명 연결 단계만 수행")
    return parser.parse_args()


def parse_eps(raw: str) -> list[int]:
    try:
        eps = [int(value.strip()) for value in raw.split(",") if value.strip()]
    except ValueError as exc:
        raise SystemExit(f"[오류] --eps 형식이 잘못됐습니다: {raw}") from exc
    if not eps or len(set(eps)) != len(eps) or any(ep not in EPISODES for ep in eps):
        raise SystemExit("[오류] --eps는 중복 없는 1,2,3,4 중 하나 이상이어야 합니다.")
    return eps


def episode_paths(ep: int) -> dict[str, Path]:
    item = EPISODES[ep]
    return {name: BASE / item[name] for name in ("video", "subtitle", "thumbnail", "metadata")}


def validate_all_files() -> None:
    missing: list[Path] = []
    for ep in EPISODES:
        paths = episode_paths(ep)
        missing.extend(path for path in paths.values() if not path.is_file())
    if missing:
        joined = "\n".join(f"  - {path}" for path in missing)
        raise SystemExit(f"[오류] 입력 파일이 없어 시작할 수 없습니다:\n{joined}")
    bad_bom = [
        episode_paths(ep)["subtitle"]
        for ep in EPISODES
        if episode_paths(ep)["subtitle"].read_bytes()[:3] != b"\xef\xbb\xbf"
    ]
    if bad_bom:
        joined = "\n".join(f"  - {path}" for path in bad_bom)
        raise SystemExit(f"[오류] 자막이 UTF-8 BOM 형식이 아닙니다:\n{joined}")


def parse_metadata(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8-sig")

    def section(name: str) -> str:
        match = re.search(
            rf"(?ms)^## {re.escape(name)}\s*\n(.*?)(?=^## |\Z)", text
        )
        if not match:
            raise RuntimeError(f"{path}: '## {name}' 절이 없습니다.")
        return match.group(1).strip()

    title = section("제목")
    description = section("설명")
    tags = [tag.strip() for tag in section("태그").split(",") if tag.strip()]
    tag_chars = len(",".join(tags))
    if len(title) > 100:
        raise RuntimeError(f"{path}: 제목이 100자를 넘습니다({len(title)}자).")
    if len(description) > 5000:
        raise RuntimeError(f"{path}: 설명이 5000자를 넘습니다({len(description)}자).")
    if tag_chars > 500:
        raise RuntimeError(f"{path}: 태그 합이 500자를 넘습니다({tag_chars}자).")
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "tag_chars": tag_chars,
    }


def publish_at_utc(ep: int) -> str:
    local = dt.datetime.strptime(EPISODES[ep]["publish_kst"], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
    return local.astimezone(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_states() -> dict[tuple[str, str], dict[str, str]]:
    latest: dict[tuple[str, str], dict[str, str]] = {}
    if not LOG_PATH.is_file():
        return latest
    with LOG_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("kind") and row.get("key"):
                latest[(row["kind"], row["key"])] = {
                    field: row.get(field, "") for field in LOG_FIELDS
                }
    return latest


def fresh_state(kind: str, key: str, ep: int | None = None) -> dict[str, str]:
    state = {field: "" for field in LOG_FIELDS}
    state.update({"kind": kind, "key": key, "ep": "" if ep is None else str(ep)})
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


def assert_channel(youtube) -> str:
    items = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
    if len(items) != 1:
        raise RuntimeError(f"관리 토큰 채널 조회 결과가 1개가 아닙니다: {len(items)}개")
    snippet = items[0]["snippet"]
    actual = snippet.get("customUrl")
    if actual != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널 불일치: 기대 {EXPECTED_CHANNEL}, 실제 {actual}")
    print(f"[채널 확인] {actual}")
    return items[0]["id"]


def upload_video(youtube, ep: int, metadata: dict[str, object]) -> str:
    from googleapiclient.http import MediaFileUpload

    paths = episode_paths(ep)
    body = {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": "27",
            "defaultLanguage": "ko",
            "defaultAudioLanguage": "ko",
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_utc(ep),
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
        },
    }
    media = MediaFileUpload(str(paths["video"]), chunksize=CHUNK_SIZE, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[EP{ep}] 업로드 {int(status.progress() * 100)}%")
    return response["id"]


def set_thumbnail(youtube, ep: int, video_id: str) -> None:
    from googleapiclient.http import MediaFileUpload

    path = episode_paths(ep)["thumbnail"]
    youtube.thumbnails().set(
        videoId=video_id,
        media_body=MediaFileUpload(str(path), mimetype="image/png"),
    ).execute()


def insert_caption(youtube, ep: int, video_id: str) -> None:
    from googleapiclient.http import MediaFileUpload

    path = episode_paths(ep)["subtitle"]
    youtube.captions().insert(
        part="snippet",
        body={"snippet": {
            "videoId": video_id,
            "language": "ko",
            "name": "한국어",
            "isDraft": False,
        }},
        media_body=MediaFileUpload(str(path), mimetype="application/octet-stream"),
    ).execute()


def list_all(request_factory) -> list[dict]:
    items: list[dict] = []
    token = None
    while True:
        response = request_factory(token).execute()
        items.extend(response.get("items", []))
        token = response.get("nextPageToken")
        if not token:
            return items


def find_or_create_playlist(youtube, apply: bool) -> str | None:
    playlists = list_all(lambda token: youtube.playlists().list(
        part="snippet,status", mine=True, maxResults=50, pageToken=token
    ))
    found = [
        item for item in playlists
        if item["snippet"].get("title") == PLAYLIST_TITLE
        and item.get("status", {}).get("privacyStatus") == "public"
    ]
    if len(found) > 1:
        raise RuntimeError(f"같은 제목의 공개 재생목록이 {len(found)}개입니다.")
    if found:
        return found[0]["id"]
    if not apply:
        print(f"[예정] 공개 재생목록 만들기: {PLAYLIST_TITLE}")
        return None
    response = youtube.playlists().insert(
        part="snippet,status",
        body={
            "snippet": {"title": PLAYLIST_TITLE},
            "status": {"privacyStatus": "public"},
        },
    ).execute()
    return response["id"]


def playlist_items(youtube, playlist_id: str) -> list[dict]:
    return list_all(lambda token: youtube.playlistItems().list(
        part="snippet,contentDetails", playlistId=playlist_id,
        maxResults=50, pageToken=token,
    ))


def ensure_playlist_item(youtube, playlist_id: str, ep: int, video_id: str) -> None:
    matches = [
        item for item in playlist_items(youtube, playlist_id)
        if item.get("contentDetails", {}).get("videoId") == video_id
    ]
    if len(matches) > 1:
        raise RuntimeError(f"재생목록에 영상이 중복되어 있습니다: {video_id}")
    if matches:
        return
    youtube.playlistItems().insert(
        part="snippet",
        body={"snippet": {
            "playlistId": playlist_id,
            "position": ep - 1,
            "resourceId": {"kind": "youtube#video", "videoId": video_id},
        }},
    ).execute()


def all_uploaded(states: dict[tuple[str, str], dict[str, str]]) -> dict[int, str] | None:
    ids: dict[int, str] = {}
    for ep in EPISODES:
        state = states.get(("episode", str(ep)))
        if not state or state.get("upload") != "ok" or not state.get("video_id"):
            return None
        ids[ep] = state["video_id"]
    return ids


def linked_description(ep: int, description: str, ids: dict[int, str], playlist_id: str) -> str:
    lines = description.splitlines()
    for target_ep, video_id in ids.items():
        prefix = f"{target_ep}편 "
        indexes = [i for i, line in enumerate(lines) if line.startswith(prefix)]
        if len(indexes) != 1 or "[링크 확인 필요]" not in lines[indexes[0]]:
            raise RuntimeError(f"EP{ep} 설명의 {target_ep}편 링크 자리표시자를 정확히 찾지 못했습니다.")
        suffix = " (지금 보는 영상)" if target_ep == ep else ""
        lines[indexes[0]] = lines[indexes[0]].replace(
            "[링크 확인 필요]", f"https://youtu.be/{video_id}{suffix}"
        )
    heading_indexes = [i for i, line in enumerate(lines) if line == "▶ 엑셀 기초 4편"]
    if len(heading_indexes) != 1:
        raise RuntimeError(f"EP{ep} 설명에서 '▶ 엑셀 기초 4편' 줄을 정확히 찾지 못했습니다.")
    playlist_line = f"재생목록: https://www.youtube.com/playlist?list={playlist_id}"
    insert_at = heading_indexes[0] + 1
    if insert_at >= len(lines) or lines[insert_at] != playlist_line:
        lines.insert(insert_at, playlist_line)
    result = "\n".join(lines)
    if "[링크 확인 필요]" in result:
        raise RuntimeError(f"EP{ep} 설명에 '[링크 확인 필요]'가 남았습니다.")
    return result


def preserved_snippet(video: dict, description: str) -> dict:
    old = video["snippet"]
    snippet = {
        "title": old["title"],
        "description": description,
        "categoryId": old["categoryId"],
    }
    for key in ("tags", "defaultLanguage", "defaultAudioLanguage"):  # snippet update 는 빠진 값을 지운다
        if key in old:
            snippet[key] = old[key]
    return snippet


def update_all_long_descriptions(youtube, playlist_id: str, states) -> None:
    ids = all_uploaded(states)
    if not ids:
        print("[보류] 4편이 모두 업로드된 뒤 긴 영상 링크를 연결합니다.")
        return
    for ep, video_id in ids.items():
        state = states[("episode", str(ep))]
        if state.get("links") == "ok":
            continue
        items = youtube.videos().list(part="snippet", id=video_id).execute().get("items", [])
        if len(items) != 1:
            raise RuntimeError(f"EP{ep} 업로드 영상을 조회하지 못했습니다: {video_id}")
        metadata = parse_metadata(episode_paths(ep)["metadata"])
        description = linked_description(ep, str(metadata["description"]), ids, playlist_id)
        youtube.videos().update(
            part="snippet",
            body={"id": video_id, "snippet": preserved_snippet(items[0], description)},
        ).execute()
        state["links"] = "ok"
        state["error"] = ""
        checkpoint(state)
        print(f"[EP{ep}] 4편 링크·재생목록 링크 연결 완료")


def insert_after_first_paragraph(description: str, line: str) -> str:
    if not description:
        return line
    match = re.search(r"\r?\n\s*\r?\n", description)
    if not match:
        return f"{description.rstrip()}\n\n{line}"
    return description[:match.start()] + "\n" + line + description[match.start():]


def save_short_backup(video_id: str, description: str) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    path = BACKUP_DIR / f"{video_id}.json"
    if not path.exists():
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(
                {
                    "videoId": video_id,
                    "description": description,
                    "backedUpAt": dt.datetime.now(dt.timezone.utc).isoformat(),
                },
                handle,
                ensure_ascii=False,
                indent=2,
            )
            handle.write("\n")
    return path


def run_shorts(youtube, channel_id: str, apply: bool, states) -> None:
    ids = all_uploaded(states)
    if not ids:
        raise RuntimeError("긴 영상 4편의 업로드 완료 체크포인트가 모두 필요합니다.")
    for ep, item in EPISODES.items():
        long_id = ids[ep]
        for label, short_id in item["shorts"]:
            state = states.get(("short", short_id), fresh_state("short", short_id, ep))
            if state.get("shorts") == "ok":
                print(f"[{label}] 이미 연결 완료, 건너뜀")
                continue
            videos = youtube.videos().list(part="snippet", id=short_id).execute().get("items", [])
            if len(videos) != 1:
                raise RuntimeError(f"{label} 쇼츠를 조회하지 못했습니다: {short_id}")
            video = videos[0]
            if video["snippet"].get("channelId") != channel_id:
                raise RuntimeError(f"{label} 쇼츠가 대상 채널 소유가 아닙니다: {short_id}")
            old_description = video["snippet"].get("description", "")
            if f"youtu.be/{long_id}" in old_description:
                print(f"[{label}] 긴 영상 링크가 이미 있어 건너뜀")
                if apply:
                    state["shorts"] = "ok"
                    checkpoint(state)
                continue
            line = f"▶ 긴 영상으로 차근차근(엑셀 기초 {ep}편): https://youtu.be/{long_id}"
            new_description = insert_after_first_paragraph(old_description, line)
            if not apply:
                print(f"[예정] {label} 첫 문단 뒤 추가: {line}")
                continue
            backup = save_short_backup(short_id, old_description)
            youtube.videos().update(
                part="snippet",
                body={"id": short_id, "snippet": preserved_snippet(video, new_description)},
            ).execute()
            state["shorts"] = "ok"
            state["error"] = ""
            checkpoint(state)
            print(f"[{label}] 설명 연결 완료 (백업: {backup})")


def run_uploads(youtube, eps: list[int], states) -> None:
    playlist_id = find_or_create_playlist(youtube, apply=True)
    assert playlist_id is not None
    for ep in eps:
        state = states.get(("episode", str(ep)), fresh_state("episode", str(ep), ep))
        states[("episode", str(ep))] = state
        metadata = parse_metadata(episode_paths(ep)["metadata"])
        try:
            if state.get("upload") != "ok" or not state.get("video_id"):
                print(f"[EP{ep}] 업로드 시작")
                state["video_id"] = upload_video(youtube, ep, metadata)
                state["publish_at"] = publish_at_utc(ep)
                state["upload"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 업로드 완료: {state['video_id']}")
            video_id = state["video_id"]
            if state.get("thumbnail") != "ok":
                set_thumbnail(youtube, ep, video_id)
                state["thumbnail"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 썸네일 완료")
            if state.get("caption") != "ok":
                insert_caption(youtube, ep, video_id)
                state["caption"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 자막 완료")
            if state.get("playlist") != "ok":
                ensure_playlist_item(youtube, playlist_id, ep, video_id)
                state["playlist"] = "ok"
                checkpoint(state)
                print(f"[EP{ep}] 재생목록 완료")
        except Exception as exc:
            state["error"] = f"{type(exc).__name__}: {exc}"
            checkpoint(state)
            done = [stage for stage in EP_STAGES if state.get(stage) == "ok"]
            print(f"[중단] EP{ep}: {state['error']}", file=sys.stderr)
            print(f"[완료 단계] {done}", file=sys.stderr)
            raise
    update_all_long_descriptions(youtube, playlist_id, states)


def print_local_preview(eps: list[int]) -> None:
    print("[모드] 로컬 미리보기(API 쓰기 0)")
    print("편 | 제목 | 설명 길이 | 태그 수 | 태그 합 | 공개 시각(KST/UTC)")
    for ep in eps:
        metadata = parse_metadata(episode_paths(ep)["metadata"])
        print(
            f"{ep} | {metadata['title']} | {len(str(metadata['description']))} | "
            f"{len(metadata['tags'])} | {metadata['tag_chars']} | "
            f"{EPISODES[ep]['publish_kst']} / {publish_at_utc(ep)}"
        )
    print("[예정] 편마다 업로드 → 썸네일 → 자막 → 공개 재생목록 삽입")
    print("[예정] 4편 업로드 완료 뒤 긴 영상 설명의 4편 링크·재생목록 링크 연결")


def print_confirmation(youtube, states, playlist_id: str | None = None) -> None:
    ids = {
        ep: state["video_id"]
        for ep in EPISODES
        if (state := states.get(("episode", str(ep))))
        and state.get("upload") == "ok"
        and state.get("video_id")
    }
    if not ids:
        print("[확인 보류] 업로드 완료 ID가 기록되지 않았습니다.")
        return
    if playlist_id is None:
        playlist_id = find_or_create_playlist(youtube, apply=False)
    in_playlist: set[str] = set()
    if playlist_id:
        in_playlist = {
            item.get("contentDetails", {}).get("videoId", "")
            for item in playlist_items(youtube, playlist_id)
        }
    print("업로드 ID | 공개 시각 | 썸네일 | 자막 | 재생목록")
    for ep, video_id in ids.items():
        videos = youtube.videos().list(part="status", id=video_id).execute().get("items", [])
        publish_at = videos[0].get("status", {}).get("publishAt", "조회 실패") if videos else "조회 실패"
        captions = youtube.captions().list(part="snippet", videoId=video_id).execute().get("items", [])
        ko_caption = any(
            item.get("snippet", {}).get("language") == "ko"
            and item.get("snippet", {}).get("name") == "한국어"
            for item in captions
        )
        state = states[("episode", str(ep))]
        print(
            f"{video_id} | {publish_at} | "
            f"{'ok' if state.get('thumbnail') == 'ok' else '-'} | "
            f"{'ok' if ko_caption else '-'} | {'ok' if video_id in in_playlist else '-'}"
        )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = parse_args()
    eps = parse_eps(args.eps)
    validate_all_files()
    metadata = {ep: parse_metadata(episode_paths(ep)["metadata"]) for ep in EPISODES}
    del metadata  # 시작 시 4편 모두 파싱·제한 검사
    states = load_states()

    if not args.apply and not args.shorts:
        print_local_preview(eps)
        return 0

    youtube = get_service()
    channel_id = assert_channel(youtube)
    if args.shorts:
        print(f"[모드] 쇼츠 연결 {'적용' if args.apply else '미리보기(API 쓰기 0)'}")
        run_shorts(youtube, channel_id, args.apply, states)
    elif args.apply:
        run_uploads(youtube, eps, states)
    states = load_states()
    print_confirmation(youtube, states)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n[중단] 사용자 취소", file=sys.stderr)
        raise SystemExit(130)
