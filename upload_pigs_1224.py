"""리플레이 전래동화 쇼츠 새 판(아기 돼지)을 해냄이 채널에 공개 업로드 — upload_shorts 를 그대로 돌린다.
사용: python upload_pigs_1224.py            시험 실행(올리지 않음)
      python upload_pigs_1224.py --publish  공개 업로드
"""
import csv
import os
import sys
from pathlib import Path

import upload_shorts as u

CSV = "videos_pigs_a_1225.csv"  # A안판. 초록판 기록은 videos_pigs_1224.csv
TOKEN = "token_manage.json"
CHANNEL = "UCOJLKO6c_eSpp-PrITGcjBA"  # 해냄이

extra = sys.argv[1:]
if extra not in ([], ["--publish"]):
    sys.exit("받는 인자는 --publish 뿐입니다: " + " ".join(extra))
os.chdir(Path(__file__).resolve().parent)
with open(CSV, encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
if len(rows) != 1 or rows[0]["video_id"] or "아기돼지" not in rows[0]["file"]:
    sys.exit("[중단] CSV 는 아직 올리지 않은 아기돼지 영상 한 줄이어야 합니다.")
if extra:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(TOKEN))
    ids = [c["id"] for c in yt.channels().list(part="id", mine=True).execute().get("items", [])]
    if ids != [CHANNEL]:
        sys.exit(f"[중단] 해냄이 채널이 아닙니다: {ids}")
u.SCOPES = ["https://www.googleapis.com/auth/youtube"]
sys.argv = ["upload_shorts.py", "--csv", CSV, "--privacy", "public", "--token", TOKEN, *([] if extra else ["--dry-run"])]
u.main()
