#!/usr/bin/env python3
"""가계부 쇼츠 EP07~12 예약 영상을 새 파일로 안전하게 교체한다.

기본은 라이브 메타데이터를 읽어 작업 계획과 설명 diff만 보여 주는 미리보기다.
실제 YouTube 변경은 --apply, 로컬 참조 변경은 --update-local을 명시해야 한다.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import difflib
import glob
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKUP_DIR = HERE / "backup_replace_1202"
LOG_PATH = HERE / "replace_log_1202.csv"
PLAYLIST_TITLE = "엑셀 가계부 → 자동화 (15편 시리즈)"
EXPECTED_CHANNEL = "@jongsoohan7966"
MANAGE_TOKEN = HERE / "token_kingshan73_manage.json"
UPLOAD_TOKEN = HERE / "token.json"
CLIENT_SECRET = HERE / "client_secret.json"
CSV_GLOB = "videos_gagyebu_series_ep*.csv"
LOG_FIELDS = [
    "timestamp", "ep", "old_id", "new_id", "publishAt", "file",
    "backup", "description", "upload", "playlist", "processing",
    "delete", "local_update", "error",
]
STAGES = ("backup", "description", "upload", "playlist", "processing", "delete")

# 첫 문장은 지시서의 일반형, 둘째는 EP12의 기존 특수 문구다.
ACCESS_SENTENCE = re.compile(
    r"\(강좌 전문과 (?:연습 파일은|12달 완성 서식은) 전자책 독자용입니다\."
)
ACCESS_REPLACEMENT = (
    "(강좌 전문과 연습 파일은 무료예요. "
    "12달 완성 서식은 전자책에 있어요."
)
EP_FROM_FILE = re.compile(r"^EP(\d+)", re.IGNORECASE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="가계부 쇼츠 EP07~12 교체 (기본: 네트워크 미리보기)"
    )
    parser.add_argument("--eps", required=True, help="쉼표 구분 EP 번호(최대 3개), 예: 7,8,9")
    parser.add_argument(
        "--files", nargs="+", metavar="EP=MP4",
        help="편별 새 MP4, 예: --files 7=videos/EP07_new.mp4 8=videos/EP08_new.mp4",
    )
    parser.add_argument("--map", dest="map_path", help="편 번호를 MP4 경로에 대응한 JSON 객체")
    parser.add_argument("--apply", action="store_true", help="실제 업로드/재생목록 교체/삭제")
    parser.add_argument(
        "--update-local", action="store_true",
        help="로그의 새 ID로 로컬 Python/CSV 참조를 갱신(네트워크 작업과 별도 실행)",
    )
    parser.add_argument(
        "--processing-timeout", type=int, default=900,
        help="업로드 처리 완료 대기 초(기본 900)",
    )
    return parser.parse_args()


def parse_eps(raw: str) -> list[int]:
    try:
        eps = [int(part.strip()) for part in raw.split(",") if part.strip()]
    except ValueError as exc:
        raise SystemExit(f"[오류] --eps 형식이 잘못됐습니다: {raw}") from exc
    if not eps or len(eps) > 3:
        raise SystemExit("[오류] --eps는 1~3편이어야 합니다(할당량 보호).")
    if len(set(eps)) != len(eps):
        raise SystemExit("[오류] --eps에 중복 번호가 있습니다.")
    invalid = [ep for ep in eps if ep < 7 or ep > 12]
    if invalid:
        raise SystemExit(f"[오류] 이 스크립트의 허용 범위는 EP07~12입니다: {invalid}")
    return eps


def normalize_mapping_key(value: object) -> int:
    match = re.fullmatch(r"(?:EP)?0*(\d+)", str(value), re.IGNORECASE)
    if not match:
        raise ValueError(f"편 번호 키를 해석할 수 없습니다: {value!r}")
    return int(match.group(1))


def load_file_overrides(args: argparse.Namespace) -> dict[int, Path]:
    result: dict[int, Path] = {}
    if args.map_path:
        with open(args.map_path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise SystemExit("[오류] --map JSON은 {편번호: mp4경로} 객체여야 합니다.")
        try:
            result.update({normalize_mapping_key(k): Path(str(v)) for k, v in data.items()})
        except ValueError as exc:
            raise SystemExit(f"[오류] {exc}") from exc
    for item in args.files or []:
        if "=" not in item:
            raise SystemExit(f"[오류] --files 항목은 EP=경로 형식이어야 합니다: {item}")
        key, value = item.split("=", 1)
        try:
            ep = normalize_mapping_key(key)
        except ValueError as exc:
            raise SystemExit(f"[오류] {exc}") from exc
        if ep in result and result[ep] != Path(value):
            raise SystemExit(f"[오류] EP{ep:02d} 파일이 --map과 --files에서 충돌합니다.")
        result[ep] = Path(value)
    return result


def read_source_rows() -> dict[int, dict[str, str]]:
    rows: dict[int, dict[str, str]] = {}
    for path_text in sorted(glob.glob(str(HERE / CSV_GLOB))):
        with open(path_text, encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                match = EP_FROM_FILE.match(row.get("file", ""))
                if not match:
                    continue
                ep = int(match.group(1))
                if ep in rows:
                    raise SystemExit(f"[오류] CSV에 EP{ep:02d}가 중복되어 있습니다.")
                row["_csv_path"] = path_text
                rows[ep] = row
    return rows


def resolve_mp4(ep: int, row: dict[str, str], overrides: dict[int, Path]) -> Path:
    if ep in overrides:
        candidate = overrides[ep]
        if not candidate.is_absolute():
            candidate = HERE / candidate
    else:
        csv_name = Path(row["file"])
        direct = [HERE / "videos_gagyebu" / csv_name, HERE / csv_name]
        candidate = next((path for path in direct if path.is_file()), None)
        if candidate is None:
            matches = sorted(HERE.glob(f"**/EP{ep:02d}*.mp4"))
            if len(matches) != 1:
                raise SystemExit(
                    f"[오류] EP{ep:02d} MP4 자동 탐색 결과가 {len(matches)}개입니다. "
                    "--files 또는 --map으로 지정하세요."
                )
            candidate = matches[0]
    candidate = candidate.resolve()
    if not candidate.is_file():
        raise SystemExit(f"[오류] EP{ep:02d} MP4가 없습니다: {candidate}")
    if candidate.suffix.lower() != ".mp4":
        raise SystemExit(f"[오류] EP{ep:02d} 파일이 MP4가 아닙니다: {candidate}")
    return candidate


def replace_description(description: str) -> tuple[str, dict[str, int]]:
    changed, access_count = ACCESS_SENTENCE.subn(ACCESS_REPLACEMENT, description, count=1)
    changed, intro_count = re.subn(r"강좌 소개 ▶", "무료 강좌 ▶", changed)
    return changed, {"access_sentence": access_count, "course_label": intro_count}


def print_description_diff(ep: int, before: str, after: str) -> None:
    print(f"\n--- EP{ep:02d} 설명 전/후 diff ---")
    for line in difflib.unified_diff(
        before.splitlines(), after.splitlines(),
        fromfile=f"EP{ep:02d}-before", tofile=f"EP{ep:02d}-after", lineterm="",
    ):
        print(line)


def get_manage_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials.from_authorized_user_file(str(MANAGE_TOKEN))
    return build("youtube", "v3", credentials=credentials)


def get_upload_service():
    # 킹스 검토(12-02): token.json 은 이 개인 채널 토큰이 아닐 수 있다 → 채널을 확인한 관리 토큰(force-ssl, 업로드 허용)으로 올린다.
    youtube = get_manage_service()
    assert_channel(youtube)
    return youtube


def assert_channel(youtube) -> None:
    response = youtube.channels().list(part="snippet", mine=True).execute()
    items = response.get("items", [])
    if len(items) != 1:
        raise RuntimeError(f"관리 토큰 채널 조회 결과가 1개가 아닙니다: {len(items)}개")
    actual = items[0]["snippet"].get("customUrl")
    if actual != EXPECTED_CHANNEL:
        raise RuntimeError(f"채널 불일치: 기대 {EXPECTED_CHANNEL}, 실제 {actual}")
    print(f"[채널 확인] {actual}")


def get_video(youtube, video_id: str, parts: str = "snippet,status") -> dict | None:
    items = youtube.videos().list(part=parts, id=video_id).execute().get("items", [])
    return items[0] if items else None


def assert_scheduled_private(ep: int, video: dict) -> None:
    status = video.get("status", {})
    if status.get("privacyStatus") != "private" or not status.get("publishAt"):
        raise RuntimeError(
            f"EP{ep:02d} 옛 영상이 예약 비공개 상태가 아닙니다: "
            f"privacyStatus={status.get('privacyStatus')}, "
            f"publishAt={status.get('publishAt', '')}"
        )


def filtered_backup(video: dict) -> dict:
    snippet = video["snippet"]
    status = video["status"]
    return {
        "id": video["id"],
        "snippet": {
            key: snippet[key]
            for key in ("title", "description", "tags", "categoryId", "defaultLanguage")
            if key in snippet
        },
        "status": {
            key: status[key]
            for key in (
                "publishAt", "privacyStatus", "selfDeclaredMadeForKids",
                "containsSyntheticMedia",
            )
            if key in status
        },
        "backedUpAt": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def save_backup(video: dict) -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    path = BACKUP_DIR / f"{video['id']}.json"
    if not path.exists():
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            json.dump(filtered_backup(video), handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    return path


def iter_playlist_items(youtube, playlist_id: str) -> list[dict]:
    result: list[dict] = []
    token = None
    while True:
        response = youtube.playlistItems().list(
            part="snippet,contentDetails", playlistId=playlist_id,
            maxResults=50, pageToken=token,
        ).execute()
        result.extend(response.get("items", []))
        token = response.get("nextPageToken")
        if not token:
            return result


def find_playlist(youtube) -> str:
    token = None
    found = []
    while True:
        response = youtube.playlists().list(
            part="snippet", mine=True, maxResults=50, pageToken=token
        ).execute()
        found.extend(
            item for item in response.get("items", [])
            if item["snippet"].get("title") == PLAYLIST_TITLE
        )
        token = response.get("nextPageToken")
        if not token:
            break
    if len(found) != 1:
        raise RuntimeError(f"대상 재생목록이 {len(found)}개입니다: {PLAYLIST_TITLE}")
    return found[0]["id"]


def playlist_position(youtube, playlist_id: str, video_id: str) -> int:
    matches = [
        item for item in iter_playlist_items(youtube, playlist_id)
        if item["contentDetails"].get("videoId") == video_id
    ]
    if len(matches) != 1:
        raise RuntimeError(f"재생목록에서 {video_id} 항목이 {len(matches)}개입니다.")
    return int(matches[0]["snippet"]["position"])


def replace_playlist_item(youtube, playlist_id: str, old_id: str, new_id: str) -> int:
    items = iter_playlist_items(youtube, playlist_id)
    old_items = [item for item in items if item["contentDetails"].get("videoId") == old_id]
    new_items = [item for item in items if item["contentDetails"].get("videoId") == new_id]
    if len(new_items) > 1 or len(old_items) > 1:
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
        items = iter_playlist_items(youtube, playlist_id)
        old_items = [item for item in items if item["contentDetails"].get("videoId") == old_id]
    for item in old_items:
        youtube.playlistItems().delete(id=item["id"]).execute()
    return position


def print_playlist_order(youtube, playlist_id: str, tries: int = 6) -> None:
    # 삭제 직후 목록이 늦게 반영된다(12-02 실측: 바로 읽으면 옛 항목이 남아 보임) → 몇 번 다시 읽고 판정
    for attempt in range(tries):
        try:
            return _print_playlist_order(youtube, playlist_id)
        except RuntimeError:
            if attempt == tries - 1:
                raise
            time.sleep(5)


def _print_playlist_order(youtube, playlist_id: str) -> None:
    items = sorted(iter_playlist_items(youtube, playlist_id), key=lambda x: x["snippet"]["position"])
    titles = [item["snippet"].get("title", "") for item in items]
    parsed = []
    for title in titles:
        match = re.search(r"\bEP\s*0*(\d+)\b", title, re.IGNORECASE)
        parsed.append(int(match.group(1)) if match else None)
    expected = list(range(1, 16))
    print("[재생목록 순서]")
    for item, ep in zip(items, parsed):
        print(f"  position={item['snippet']['position']:>2} EP={ep!s:<4} {item['contentDetails']['videoId']}")
    if parsed != expected:
        raise RuntimeError(f"재생목록 EP1~15 순서 확인 실패: {parsed}")
    print("[재생목록 확인] EP1~15 순서 정상")


def make_upload_body(video: dict, description: str) -> dict:
    snippet = video["snippet"]
    old_status = video["status"]
    new_snippet = {
        key: snippet[key]
        for key in ("title", "tags", "categoryId", "defaultLanguage")
        if key in snippet
    }
    new_snippet["description"] = description
    new_status = {"privacyStatus": "private"}
    for key in ("publishAt", "selfDeclaredMadeForKids", "containsSyntheticMedia"):
        if key in old_status:
            new_status[key] = old_status[key]
    return {"snippet": new_snippet, "status": new_status}


def upload_video(youtube, path: Path, body: dict) -> str:
    from upload_shorts import upload_one

    return upload_one(youtube, str(path), body)


def wait_until_processed(youtube, video_id: str, timeout: int) -> dict:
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
                return video
            if upload_status in {"failed", "rejected", "deleted"} or processing_status in {"failed", "terminated"}:
                raise RuntimeError(f"새 영상 처리 실패: {state}")
        if time.monotonic() >= deadline:
            raise RuntimeError(f"새 영상 처리 완료를 {timeout}초 안에 확인하지 못했습니다: {state}")
        time.sleep(10)


def load_latest_states() -> dict[tuple[int, str], dict[str, str]]:
    latest: dict[tuple[int, str], dict[str, str]] = {}
    if not LOG_PATH.exists():
        return latest
    with open(LOG_PATH, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                key = (int(row["ep"]), row["old_id"])
            except (KeyError, ValueError):
                continue
            latest[key] = {field: row.get(field, "") for field in LOG_FIELDS}
    return latest


def fresh_state(ep: int, old_id: str, path: Path, publish_at: str = "") -> dict[str, str]:
    state = {field: "" for field in LOG_FIELDS}
    state.update({
        "ep": str(ep), "old_id": old_id, "publishAt": publish_at,
        "file": str(path),
    })
    return state


def append_checkpoint(state: dict[str, str]) -> None:
    state["timestamp"] = dt.datetime.now(dt.timezone.utc).isoformat()
    new_file = not LOG_PATH.exists()
    with open(LOG_PATH, "a", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerow(state)


def remaining_stages(state: dict[str, str]) -> list[str]:
    return [stage for stage in STAGES if state.get(stage) != "ok"]


def run_preview(youtube, eps: list[int], rows: dict[int, dict[str, str]], paths: dict[int, Path]) -> None:
    playlist_id = find_playlist(youtube)
    for ep in eps:
        row = rows[ep]
        old_id = row.get("video_id", "")
        if not old_id:
            raise RuntimeError(f"EP{ep:02d} CSV에 옛 video_id가 없습니다.")
        video = get_video(youtube, old_id)
        if video is None:
            raise RuntimeError(f"EP{ep:02d} 옛 영상을 조회하지 못했습니다: {old_id}")
        assert_scheduled_private(ep, video)
        changed, counts = replace_description(video["snippet"].get("description", ""))
        if changed == video["snippet"].get("description", ""):
            raise RuntimeError(f"EP{ep:02d} 설명에서 바꿀 문구가 없습니다. 작업을 중단합니다.")
        print_description_diff(ep, video["snippet"]["description"], changed)
        position = playlist_position(youtube, playlist_id, old_id)
        status = video["status"]
        print(
            f"[미리보기] EP{ep:02d} old={old_id}, file={paths[ep]}, "
            f"publishAt={status.get('publishAt', '')}, position={position}, 치환={counts}"
        )
        print("  예정: private 업로드 → 같은 position 삽입/옛 항목 제거 → 처리 완료 확인 → 옛 영상 삭제")


def run_apply(youtube, eps: list[int], rows: dict[int, dict[str, str]], paths: dict[int, Path], timeout: int) -> None:
    playlist_id = find_playlist(youtube)
    latest = load_latest_states()
    upload_youtube = None
    for ep in eps:
        old_id = rows[ep].get("video_id", "")
        if not old_id:
            raise RuntimeError(f"EP{ep:02d} CSV에 옛 video_id가 없습니다.")
        state = latest.get((ep, old_id), fresh_state(ep, old_id, paths[ep]))
        state["file"] = str(paths[ep])
        state["error"] = ""
        if state.get("delete") == "ok":
            print(f"[EP{ep:02d}] 이미 교체 완료, 건너뜀: old={old_id}, new={state.get('new_id')}")
            continue
        try:
            video = get_video(youtube, old_id)
            if video is None:
                raise RuntimeError("옛 영상을 조회하지 못했고 삭제 완료 체크포인트도 없습니다.")
            assert_scheduled_private(ep, video)
            status = video["status"]
            state["publishAt"] = status.get("publishAt", "")
            changed, counts = replace_description(video["snippet"].get("description", ""))
            if changed == video["snippet"].get("description", ""):
                raise RuntimeError("설명에서 바꿀 문구가 없습니다. 업로드하지 않습니다.")
            print_description_diff(ep, video["snippet"]["description"], changed)
            print(f"[EP{ep:02d}] 설명 치환 수: {counts}")

            expected_backup = BACKUP_DIR / f"{old_id}.json"
            if state.get("backup") != "ok" or not expected_backup.is_file():
                backup_path = save_backup(video)
                state["backup"] = "ok"
                append_checkpoint(state)
                print(f"[EP{ep:02d}] 백업: {backup_path}")
            if state.get("description") != "ok":
                state["description"] = "ok"
                append_checkpoint(state)

            if state.get("upload") != "ok" or not state.get("new_id"):
                if upload_youtube is None:
                    upload_youtube = get_upload_service()
                body = make_upload_body(video, changed)
                print(f"[EP{ep:02d}] 새 영상 업로드 시작: {paths[ep]}")
                state["new_id"] = upload_video(upload_youtube, paths[ep], body)
                state["upload"] = "ok"
                append_checkpoint(state)
                print(f"[EP{ep:02d}] 업로드 완료: {state['new_id']}")

            if state.get("playlist") != "ok":
                position = replace_playlist_item(youtube, playlist_id, old_id, state["new_id"])
                state["playlist"] = "ok"
                append_checkpoint(state)
                print(f"[EP{ep:02d}] 재생목록 position {position} 교체 완료")
                print_playlist_order(youtube, playlist_id)

            if state.get("processing") != "ok":
                wait_until_processed(youtube, state["new_id"], timeout)
                state["processing"] = "ok"
                append_checkpoint(state)

            if state.get("delete") != "ok":
                if state.get("processing") != "ok":
                    raise RuntimeError("처리 완료 체크포인트가 없어 옛 영상을 삭제할 수 없습니다.")
                youtube.videos().delete(id=old_id).execute()
                state["delete"] = "ok"
                append_checkpoint(state)
                print(f"[EP{ep:02d}] 옛 영상 삭제 완료: {old_id}")
        except Exception as exc:
            state["error"] = f"{type(exc).__name__}: {exc}"
            append_checkpoint(state)
            print(f"[중단] EP{ep:02d}: {state['error']}", file=sys.stderr)
            print(f"[완료 단계] {[s for s in STAGES if state.get(s) == 'ok']}", file=sys.stderr)
            print(f"[남은 단계] {remaining_stages(state)}", file=sys.stderr)
            raise
    print_playlist_order(youtube, playlist_id)


def backup_local_file(path: Path) -> Path:
    backup = Path(str(path) + ".bak_1202")
    if not backup.exists():
        shutil.copy2(path, backup)
    return backup


def update_csv_reference(path: Path, ep: int, old_id: str, new_id: str, new_file: Path) -> bool:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames
        rows = list(reader)
    if not fieldnames:
        return False
    changed = False
    for row in rows:
        match = EP_FROM_FILE.match(row.get("file", ""))
        row_ep = int(match.group(1)) if match else None
        if row.get("video_id") == old_id or row_ep == ep:
            if row.get("video_id") not in {old_id, new_id}:
                raise RuntimeError(
                    f"{path.name} EP{ep:02d}의 video_id가 예상과 다릅니다: {row.get('video_id')}"
                )
            replacements = {
                "file": new_file.name,
                "video_id": new_id,
                "url": f"https://youtu.be/{new_id}",
            }
            for key, value in replacements.items():
                if key in row and row[key] != value:
                    row[key] = value
                    changed = True
    if changed:
        backup_local_file(path)
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    return changed


def update_python_references(path: Path, replacements: dict[str, str]) -> bool:
    text = path.read_text(encoding="utf-8")
    changed = text
    for old_id, new_id in replacements.items():
        changed = changed.replace(old_id, new_id)
    if changed == text:
        return False
    backup_local_file(path)
    path.write_text(changed, encoding="utf-8", newline="\n")
    return True


def run_update_local(eps: list[int], rows: dict[int, dict[str, str]], paths: dict[int, Path]) -> None:
    latest = load_latest_states()
    selected: dict[int, dict[str, str]] = {}
    for ep in eps:
        old_id = rows[ep].get("video_id", "")
        # CSV가 이미 갱신된 재실행이면 로그에서 해당 EP의 완료 교체를 찾는다.
        candidates = [
            state for (logged_ep, _), state in latest.items()
            if logged_ep == ep and state.get("new_id")
        ]
        state = latest.get((ep, old_id))
        if not state and candidates:
            state = candidates[-1]
            old_id = state["old_id"]
        if not state or state.get("delete") != "ok" or not state.get("new_id"):
            raise RuntimeError(f"EP{ep:02d}의 교체 완료 로그(new_id/delete=ok)가 없습니다.")
        selected[ep] = state

    replacements = {state["old_id"]: state["new_id"] for state in selected.values()}
    changed_files: list[Path] = []
    for py_path in sorted(HERE.glob("*.py")):
        if py_path.name == Path(__file__).name:
            continue
        if update_python_references(py_path, replacements):
            changed_files.append(py_path)
            print(f"[로컬 갱신] Python: {py_path.name}")
    for ep, state in selected.items():
        csv_path = Path(rows[ep]["_csv_path"])
        if update_csv_reference(csv_path, ep, state["old_id"], state["new_id"], paths[ep]):
            changed_files.append(csv_path)
            print(f"[로컬 갱신] CSV: {csv_path.name}")
        state["local_update"] = "ok"
        state["error"] = ""
        append_checkpoint(state)
    print(f"[로컬 갱신 완료] 변경 파일 {len(set(changed_files))}개")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = parse_args()
    eps = parse_eps(args.eps)
    if args.apply and args.update_local:
        raise SystemExit("[오류] --apply와 --update-local은 별도 단계로 실행하세요.")
    if args.processing_timeout < 0:
        raise SystemExit("[오류] --processing-timeout은 0 이상이어야 합니다.")
    rows = read_source_rows()
    missing = [ep for ep in eps if ep not in rows]
    if missing:
        raise SystemExit(f"[오류] 원천 CSV에 없는 편입니다: {missing}")
    overrides = load_file_overrides(args)
    paths = {ep: resolve_mp4(ep, rows[ep], overrides) for ep in eps}

    if args.update_local:
        run_update_local(eps, rows, paths)
        return 0

    youtube = get_manage_service()
    assert_channel(youtube)
    if args.apply:
        run_apply(youtube, eps, rows, paths, args.processing_timeout)
    else:
        print("[모드] 미리보기(YouTube 쓰기 없음)")
        run_preview(youtube, eps, rows, paths)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n[중단] 사용자 취소", file=sys.stderr)
        raise SystemExit(130)
