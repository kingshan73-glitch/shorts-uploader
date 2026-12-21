"""중학교 소설 읽기 쇼츠를 해냄이 채널에 공개 업로드 — token_manage.json(youtube 스코프, 해냄이 확인)으로 upload_shorts 를 그대로 돌린다."""
import sys

import upload_shorts as u

u.SCOPES = ["https://www.googleapis.com/auth/youtube"]
sys.argv = ["upload_shorts.py", "--csv", "videos_novel_1221.csv", "--privacy", "public", "--token", "token_manage.json"]
u.main()
