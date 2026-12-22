"""CSV와 업로드된 영상을 대조하고 요청한 경우에만 상태를 변경한다."""

import argparse
import csv
import sys


CSV_COLUMNS = {"file", "title", "description", "tags", "publish_at", "status", "video_id", "url"}
STATUS_DEFAULTS = {
    "selfDeclaredMadeForKids": False,
    "embeddable": True,
    "license": "youtube",
    "publicStatsViewable": True,
}


def make_service(token):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    return build("youtube", "v3", credentials=Credentials.from_authorized_user_file(token))


def csv_row(path, video_id):
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            names = reader.fieldnames or []
            if len(names) != len(set(names)):
                raise SystemExit("[중단] CSV에 같은 이름의 열이 두 개 이상 있습니다.")
            missing = CSV_COLUMNS.difference(names)
            if missing:
                raise SystemExit(f"[중단] CSV에 필요한 열이 없습니다: {', '.join(sorted(missing))}")
            rows = [row for row in reader if row["video_id"] == video_id]
    except (OSError, UnicodeError, csv.Error) as error:
        raise SystemExit(f"[중단] CSV를 읽을 수 없습니다: {error}") from None
    if len(rows) != 1:
        raise SystemExit(f"[중단] CSV에서 영상 ID가 정확히 한 행이어야 합니다. 일치 행 {len(rows)}개")
    if any(rows[0][key] is None for key in CSV_COLUMNS):
        raise SystemExit("[중단] CSV의 일치 행에 누락된 값이 있습니다.")
    return rows[0]


def lookup(videos, video_id):
    items = videos.list(part="snippet,status,processingDetails", id=video_id).execute().get("items")
    if not items:
        raise SystemExit("[중단] 영상 조회 결과가 없습니다.")
    return items[0]


def normalize_description(value):
    return value.replace("\r\n", "\n").strip()


def processing_failed(video):
    processing = video.get("processingDetails", {}).get("processingStatus", "알 수 없음")
    upload = video["status"].get("uploadStatus", "알 수 없음")
    print("처리 상태:", processing, "업로드 상태:", upload)
    failed = processing in ("failed", "terminated") or upload in ("failed", "rejected", "deleted")
    if failed:
        print("[중단] 유튜브가 처리하지 못했거나 거부한 영상입니다.")
    return failed


def main(argv=None, service=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="CSV와 업로드된 영상을 대조합니다.")
    parser.add_argument("video_id", help="조회할 영상 ID")
    parser.add_argument("--csv", required=True, help="업로드에 사용한 CSV")
    parser.add_argument("--apply", action="store_true", help="영상 상태 변경")
    parser.add_argument("--ai", choices=("yes", "no"), help="합성 콘텐츠 여부")
    parser.add_argument("--public", action="store_true", help="영상을 공개로 변경")
    parser.add_argument("--token", default="token_manage.json", help="관리용 토큰 파일")
    args = parser.parse_args(argv)
    if not args.apply and (args.ai is not None or args.public):
        parser.error("--ai와 --public은 --apply와 함께 사용해야 합니다.")
    if args.apply and args.ai is None:
        parser.error("--apply에는 --ai yes 또는 --ai no가 필요합니다.")

    row = csv_row(args.csv, args.video_id)
    videos = (make_service(args.token) if service is None else service).videos()
    video = lookup(videos, args.video_id)
    snippet, status = video["snippet"], video["status"]
    matches = {
        "제목": snippet["title"] == row["title"],
        "설명": normalize_description(snippet["description"]) == normalize_description(row["description"]),
        "태그": sorted(snippet.get("tags", [])) == sorted(tag.strip() for tag in row["tags"].split(";") if tag.strip()),
    }
    for label, same in matches.items():
        print(f"{label}: {'일치' if same else '불일치'}")
    print("채널:", snippet.get("channelTitle", "알 수 없음"))
    print("공개 상태:", status["privacyStatus"], "예약 시각:", status.get("publishAt", "없음"))
    print("아동용:", status.get("madeForKids", status.get("selfDeclaredMadeForKids", "알 수 없음")),
          "합성:", status.get("containsSyntheticMedia", "알 수 없음"))
    if processing_failed(video):
        return 1
    if not all(matches.values()):
        print("[중단] 영상과 CSV의 메타데이터가 다릅니다.")
        return 1
    if not args.apply:
        return 0
    if "publishAt" in status:
        raise SystemExit("[중단] 예약된 영상의 상태는 변경할 수 없습니다.")

    expected = {key: status.get(key, default) for key, default in STATUS_DEFAULTS.items()}
    expected["privacyStatus"] = "public" if args.public else status["privacyStatus"]
    expected["containsSyntheticMedia"] = args.ai == "yes"
    videos.update(part="status", body={"id": args.video_id, "status": expected}).execute()

    after_video = lookup(videos, args.video_id)
    after = after_video["status"]
    print("변경 후 공개 상태:", after.get("privacyStatus", "알 수 없음"))
    mismatches = []
    for key, value in expected.items():
        actual = after.get(key)
        if key == "containsSyntheticMedia" and actual is None:
            print("합성 여부는 스튜디오 화면에서 확인하세요.")
        elif actual != value:
            mismatches.append(key)
            print(f"변경 후 {key} 불일치: 기대값 {value!r}, 조회값 {actual!r}")
    return int(processing_failed(after_video) or bool(mismatches))


if __name__ == "__main__":
    sys.exit(main())
