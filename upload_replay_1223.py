"""리플레이 전래동화 쇼츠를 해냄이 채널에 공개 업로드 — token_manage.json(youtube 스코프, 해냄이 확인)으로 upload_shorts 를 그대로 돌린다.
사용: python upload_replay_1223.py [--dry-run]   (그 밖의 인자는 공개 설정·CSV 를 덮을 수 있어 받지 않는다)
"""
import os
import sys
from pathlib import Path

import upload_shorts as u

extra = sys.argv[1:]
if extra not in ([], ["--dry-run"]):
    sys.exit("받는 인자는 --dry-run 뿐입니다: " + " ".join(extra))
os.chdir(Path(__file__).resolve().parent)
u.SCOPES = ["https://www.googleapis.com/auth/youtube"]
sys.argv = ["upload_shorts.py", "--csv", "videos_replay_1223.csv", "--privacy", "public", "--token", "token_manage.json", *extra]
u.main()
