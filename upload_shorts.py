#!/usr/bin/env python3
"""Shorts Batch Uploader - 로컬 폴더의 mp4 를 CSV 메타데이터로 본인 채널에 일괄 업로드."""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CSV_FIELDS = ["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"]
CHUNK_SIZE = 8 * 1024 * 1024
MAX_RETRIES = 3


def parse_args():
    p = argparse.ArgumentParser(description="Shorts Batch Uploader")
    p.add_argument("--csv", default="videos.csv", help="메타데이터 CSV (기본 videos.csv)")
    p.add_argument("--dir", default="./videos", help="mp4 폴더 (기본 ./videos)")
    p.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    p.add_argument("--dry-run", action="store_true", help="CSV와 업로드 기록을 읽어 실행 계획만 표시")
    p.add_argument("--client-secret", default="client_secret.json")
    p.add_argument("--token", default="token.json")
    p.add_argument("--limit", type=int, default=0, help="이번 실행에서 최대 N개만 업로드 (0=전부)")
    p.add_argument("--force-reupload", metavar="FILE", action="append", default=[],
                   help="결과 불명으로 멈춘 파일을 스튜디오에서 없는 것을 확인한 뒤 다시 올림 (여러 번 지정 가능)")
    return p.parse_args()


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in CSV_FIELDS:
            r.setdefault(k, "")
            r[k] = (r[k] or "").strip()
    return rows


def write_csv(path, rows):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="",
                                         dir=Path(path).parent, suffix=".uploads.tmp", delete=False) as f:
            temporary = f.name
            w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(MAX_RETRIES + 1):
            try:
                os.replace(temporary, path)
                temporary = None
                return
            except PermissionError:
                if attempt == MAX_RETRIES:
                    raise
                time.sleep(0.2)
    finally:
        if temporary is not None:
            os.unlink(temporary)


@contextmanager
def journal_lock(path):
    # CSV는 교체되므로 재실행과 동시 실행은 교체하지 않는 기록 파일로 조정한다.
    with path.open("ab", buffering=0) as f:
        if os.name == "nt":
            import msvcrt

            # 기록을 읽고 쓰는 데 영향을 주지 않도록 파일 끝 바깥의 한 바이트를 잠근다.
            f.seek(1 << 40)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as e:
                raise OSError("같은 CSV 로 다른 업로드가 실행 중입니다. 끝난 뒤 다시 실행하세요.") from e
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def read_journal(path):
    """영상 내용(sha256)별 마지막 (event, video_id). 이름이 바뀌어도 같은 영상이면 같은 기록이다."""
    states = {}
    try:
        f = path.open("rb")
    except FileNotFoundError:
        return states
    with f:
        for line_no, line in enumerate(f, 1):
            try:
                record = json.loads(line.decode("utf-8"))
                event = record["event"]
                name = record["file"]
                digest = record["sha256"]
                vid = record["video_id"]
                at = record["at"]
                if (not line.endswith(b"\n") or event not in ("started", "uploaded", "failed")
                        or not isinstance(name, str) or not name
                        or not re.fullmatch(r"[0-9a-f]{64}", digest)
                        or (event == "uploaded" and (not isinstance(vid, str) or not vid))
                        or (event != "uploaded" and vid is not None)
                        or datetime.fromisoformat(at).tzinfo is None):
                    raise ValueError
            except (ValueError, TypeError, KeyError) as e:
                raise ValueError(f"업로드 기록 {path}의 {line_no}번째 줄이 깨졌습니다. 이 파일을 지우면 중복 업로드를 막지 못합니다. "
                                 "먼저 스튜디오에서 그 영상이 있는지 보고, 있으면 CSV 에 영상 ID 를 적은 다음 그 줄을 고치세요.") from e
            if states.get(digest, (None, None))[0] != "uploaded":  # 한 번 성공한 영상은 뒤 기록이 덮지 못한다
                states[digest] = (event, vid)
    return states


def append_event(path, key, event, video_id=None):
    name, digest = key
    record = dict(event=event, file=name, sha256=digest, video_id=video_id,
                  at=datetime.now(timezone.utc).isoformat())
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def video_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate(row, video_dir, privacy):
    """(경고목록, 오류목록) 반환. 오류가 있으면 그 행은 건너뛴다."""
    warns, errs = [], []
    if not row["file"]:
        errs.append("file 비어 있음")
    elif not os.path.isfile(os.path.join(video_dir, row["file"])):
        warns.append(f"파일 없음: {os.path.join(video_dir, row['file'])}")
    if not row["title"]:
        errs.append("title 비어 있음")
    elif len(row["title"]) > 100:
        errs.append("title 100자 초과")
    if row["publish_at"] and privacy != "private":
        errs.append("publish_at 지정 시 --privacy 는 private 이어야 함")
    return warns, errs


def get_service(client_secret, token_path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("[인증] 토큰 갱신 중...")
            creds.refresh(Request())
        else:
            if not os.path.exists(client_secret):
                sys.exit(f"[오류] {client_secret} 이 없습니다. Google Cloud 콘솔에서 OAuth 클라이언트를 내려받아 두세요.")
            print("[인증] 브라우저에서 Google 로그인 창이 열립니다...")
            flow = InstalledAppFlow.from_client_secrets_file(client_secret, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        print(f"[인증] 토큰 저장: {token_path}")
    return build("youtube", "v3", credentials=creds)


def build_body(row, privacy):
    tags = [t.strip() for t in row["tags"].split(";") if t.strip()]
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if row["publish_at"]:
        status["publishAt"] = row["publish_at"]
    return {
        "snippet": {
            "title": row["title"],
            "description": row["description"],
            "tags": tags,
            "categoryId": "27",
            "defaultLanguage": "ko",
        },
        "status": status,
    }


def upload_one(youtube, path, body):
    """영상 ID 반환. 유튜브에 영상이 생겼을 리 없는 실패면 예외에 not_uploaded = True 를 달아 던진다."""
    from httplib2 import HttpLib2Error
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(path, chunksize=CHUNK_SIZE, resumable=True)
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    retries = 0
    doubtful = False  # 조각을 보낸 뒤 응답을 잃은 적이 있으면, 이후 4xx 도 이미 완료된 영상일 수 있다
    while True:
        try:
            st, resp = req.next_chunk()
        except (HttpError, OSError, HttpLib2Error) as e:
            refused = isinstance(e, HttpError) and not 500 <= e.resp.status < 600
            if retries == MAX_RETRIES or refused:
                e.not_uploaded = not req.resumable_uri or (
                    refused and not doubtful and 400 <= e.resp.status < 500 and e.resp.status not in (404, 410))
                raise
            doubtful = doubtful or bool(req.resumable_uri)
            if not isinstance(e, HttpError) and req.resumable_uri:
                # 라이브러리 버전과 관계없이 다음 next_chunk 가 진행 상태부터 조회하게 한다.
                req._in_error_state = True
            retries += 1
            wait = 2 ** retries
            print(f"    서버 또는 연결 오류, {wait}초 후 재시도 ({retries}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        retries = 0
        if resp is not None:
            return resp["id"]
        if st:
            print(f"    진행 {int(st.progress() * 100)}%")


def save_upload_result(csv_path, rows, row, vid):
    url = f"https://youtu.be/{vid}"
    row["status"], row["video_id"], row["url"] = "uploaded", vid, url
    write_csv(csv_path, rows)


def run_batch(a, journal):
    states = read_journal(journal)
    rows = read_csv(a.csv)
    print(f"[시작] CSV {a.csv} ({len(rows)}행), 폴더 {a.dir}, 공개설정 {a.privacy}"
          + (", DRY-RUN" if a.dry_run else ""))

    results = []  # (파일명, 영상 ID, URL, 처리 결과)
    forced = set(a.force_reupload)
    unknown = forced - {row["file"] for row in rows}
    if unknown:
        raise ValueError("--force-reupload 파일이 CSV 에 없습니다: " + ", ".join(sorted(unknown)))
    youtube = None
    done = 0
    for i, row in enumerate(rows, 1):
        name = row["file"] or f"(행 {i})"
        if row["status"] == "uploaded":
            print(f"[{i}] {name}: 이미 업로드됨, 건너뜀 ({row['video_id']})")
            results.append((name, row["video_id"], row["url"], "건너뜀"))
            continue
        path = os.path.join(a.dir, row["file"])
        key = None
        if row["file"] and os.path.isfile(path):
            try:
                key = (row["file"], video_hash(path))
            except OSError as e:
                print(f"[{i}] {name}: 영상 해시 계산 실패 - {e}")
                results.append((name, "", "", "실패"))
                continue
        event, vid = states.get(key and key[1], (None, None))
        # 성공 기록은 강제 옵션보다 우선한다 - 같은 강제 명령을 다시 실행해도 또 올라가지 않는다.
        if event == "uploaded":
            url = f"https://youtu.be/{vid}"
            result = "복구 예정" if a.dry_run else "복구"
            if a.dry_run:
                print(f"[{i}] {name}: 업로드 기록이 있어 건너뜀, CSV 복구 예정 ({vid} {url})")
            else:
                try:
                    save_upload_result(a.csv, rows, row, vid)
                    print(f"[{i}] {name}: 업로드 기록에서 CSV 복구 ({vid} {url})")
                except OSError as e:
                    print(f"[{i}] {name}: CSV 복구 실패 ({vid} {url}) - {e}")
                    result = "CSV 저장 실패"
            results.append((name, vid, url, result))
            continue
        if event == "started" and row["file"] not in forced:
            print(f"[{i}] {name}: 업로드 결과 불명, 건너뜀. 유튜브 스튜디오에서 확인하세요. "
                  f'영상이 있으면 CSV에 직접 적고, 없을 때만 --force-reupload "{name}"으로 다시 올리세요.')
            results.append((name, "", "", "실패"))
            continue
        if a.limit and done >= a.limit:
            print(f"[{i}] {name}: --limit {a.limit} 도달, 건너뜀")
            results.append((name, "", "", "건너뜀"))
            continue

        warns, errs = validate(row, a.dir, a.privacy)
        for w in warns:
            print(f"[{i}] {name}: 경고 - {w}")
        if errs:
            for e in errs:
                print(f"[{i}] {name}: 오류 - {e}")
            results.append((name, "", "", "실패"))
            continue

        body = build_body(row, a.privacy)
        if a.dry_run:
            sched = f", 예약 {row['publish_at']}" if row["publish_at"] else ""
            print(f"[{i}] {name}: 업로드 예정 - 제목 '{row['title']}', 태그 {body['snippet']['tags']}{sched}")
            results.append((name, "", "", "미리보기" if not warns else "미리보기(파일 없음)"))
            done += 1
            continue
        if key is None:
            results.append((name, "", "", "실패"))
            continue

        if youtube is None:
            youtube = get_service(a.client_secret, a.token)
        from googleapiclient.errors import HttpError

        print(f"[{i}] {name}: 업로드 시작")
        try:
            append_event(journal, key, "started")
        except (Exception, KeyboardInterrupt) as e:
            print(f"[{i}] {name}: 시작 기록 저장 실패, 배치 중단 - {e}")
            results.append((name, "", "", "실패"))
            break
        states[key[1]] = ("started", None)
        forced.discard(row["file"])
        try:
            vid = upload_one(youtube, path, body)
            if not isinstance(vid, str) or not vid:
                raise ValueError("업로드 응답에 영상 ID가 없습니다.")
        except (Exception, KeyboardInterrupt) as e:
            results.append((name, "", "", "실패"))
            if getattr(e, "not_uploaded", False):
                reason = f"HTTP {e.resp.status}" if isinstance(e, HttpError) else type(e).__name__
                print(f"[{i}] {name}: 업로드 실패, 유튜브에 올라가지 않음 ({reason})")
                try:
                    append_event(journal, key, "failed")
                except (Exception, KeyboardInterrupt) as journal_error:
                    print(f"[{i}] {name}: 실패 기록 저장 실패, 배치 중단 - {journal_error}")
                    break
                states[key[1]] = ("failed", None)
                if not isinstance(e, HttpError):
                    print("인터넷 연결을 확인한 뒤 다시 실행하세요. 배치 중단")
                    break
            else:
                print(f"[{i}] {name}: 업로드 결과 불명 ({type(e).__name__}), 시작 기록 유지. "
                      "다시 올리기 전에 유튜브 스튜디오에서 확인하세요.")
                if isinstance(e, KeyboardInterrupt):
                    break
        else:
            url = f"https://youtu.be/{vid}"
            journal_ok = True
            try:
                append_event(journal, key, "uploaded", vid)
                states[key[1]] = ("uploaded", vid)
            except (Exception, KeyboardInterrupt) as e:
                journal_ok = False
                print(f"\n!!! 업로드 완료 기록 저장 실패, 배치 중단 - {e}\n"
                      f"!!! {name} | 영상 ID {vid} | URL {url}", flush=True)
            result = "완료" if journal_ok else "기록 저장 실패"
            try:
                save_upload_result(a.csv, rows, row, vid)
                if journal_ok:
                    print(f"[{i}] {name}: 완료 {url}")
            except (Exception, KeyboardInterrupt) as e:
                if journal_ok:
                    print(f"[{i}] {name}: ID {vid} | URL {url} | "
                          f"업로드는 됐음, 다시 실행하면 기록에서 CSV 를 채움 - {e}")
                    result = "CSV 저장 실패"
                else:
                    print(f"[{i}] {name}: CSV 저장도 실패. 위 ID와 URL을 CSV에 직접 적으세요 - {e}")
                if isinstance(e, KeyboardInterrupt):
                    journal_ok = False
            results.append((name, vid, url, result))
            if not journal_ok:
                break
        done += 1
        time.sleep(2)

    print("\n== 결과 요약 ==")
    print(f"{'파일':<32} {'영상 ID':<14} {'URL':<30} 처리 결과")
    for f, v, u, r in results:
        print(f"{f:<32} {v:<14} {u:<30} {r}")
    failed = sum(1 for r in results if r[3].endswith("실패"))
    print(f"\n총 {len(results)}행, 실패 {failed}건")
    return 1 if failed else 0


def main():
    a = parse_args()
    if not os.path.isfile(a.csv):
        sys.exit(f"[오류] CSV 없음: {a.csv}")
    journal = Path(a.csv).with_suffix(".uploads.jsonl")
    try:
        if a.dry_run:
            code = run_batch(a, journal)
        else:
            with journal_lock(journal):
                code = run_batch(a, journal)
    except (OSError, ValueError) as e:
        print(f"[오류] 업로드 배치 중단 - {e}", file=sys.stderr)
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
