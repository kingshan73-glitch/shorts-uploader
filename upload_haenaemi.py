"""CSV 한 줄(아직 안 올린 영상 하나)을 해냄이 채널에 올린다 — upload_shorts 를 그대로 돌리는 공용 실행기.
사용: python upload_haenaemi.py <CSV>            시험 실행(올리지 않음)
      python upload_haenaemi.py <CSV> --private  비공개(대기) 업로드 — 기본 순서. 확인받은 뒤 set_public_one.py 로 공개
      python upload_haenaemi.py <CSV> --publish  바로 공개 업로드
"""
import csv
import os
import sys
from pathlib import Path

import upload_shorts as u

TOKEN = "token_manage.json"
CHANNEL = "UCOJLKO6c_eSpp-PrITGcjBA"  # 해냄이


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-") or args[1:] not in ([], ["--private"], ["--publish"]):
        sys.exit(__doc__)
    path, send = args[0], len(args) == 2
    privacy = "public" if args[1:] == ["--publish"] else "private"
    os.chdir(Path(__file__).resolve().parent)
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 1 or any(rows[0][k] for k in ("video_id", "status", "publish_at")):
        sys.exit("[중단] CSV 는 아직 올리지 않은, 예약 없는 영상 한 줄이어야 합니다.")
    if Path(rows[0]["file"]).name != rows[0]["file"]:
        sys.exit("[중단] file 칸에는 videos/ 폴더 안 파일 이름만 적습니다.")
    if send:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(TOKEN))
        ids = [c["id"] for c in yt.channels().list(part="id", mine=True).execute().get("items", [])]
        if ids != [CHANNEL]:
            sys.exit(f"[중단] 해냄이 채널이 아닙니다: {ids}")
        u.get_service = lambda *_: yt  # 채널을 확인한 바로 그 연결로 올린다
    u.SCOPES = ["https://www.googleapis.com/auth/youtube"]
    sys.argv = ["upload_shorts.py", "--csv", path, "--privacy", privacy, "--token", TOKEN, *([] if send else ["--dry-run"])]
    u.main()


if __name__ == "__main__":
    main()
