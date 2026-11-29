# -*- coding: utf-8 -*-
"""가계부 따라하기 10분 영상 2판 마무리(2026-11-30, 팀장 지시: 1판 지워줘)
- 새 영상에 썸네일, AI 합성 표시(containsSyntheticMedia=False)
- 두 영상이 모두 개인 채널 「가계부 졸업한 한팀장」 것인지 확인한 뒤에만 1판 삭제
사용: python gagyebu_long_v2_1130.py            (확인만)
      python gagyebu_long_v2_1130.py --delete-old  (1판 삭제까지)"""
import sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

sys.stdout.reconfigure(encoding="utf-8")
NEW, OLD = "DV-jFF0Tu4M", "H97vpjeWlmY"
THUMB = r"D:/Claude/kinghama/life/outputs/promo_20261129/longform/thumb_1280x720.png"
up = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_kingshan73.json"))
mg = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_kingshan73_manage.json"))
r = mg.videos().list(part="snippet,status,contentDetails", id=f"{NEW},{OLD}").execute()
info = {i["id"]: i for i in r["items"]}
for v in (NEW, OLD):
    i = info.get(v)
    print(v, "|", i and i["snippet"]["channelTitle"], "|", i and i["snippet"]["title"], "|", i and i["status"]["privacyStatus"], "|", i and i["contentDetails"].get("duration"), "|", i and i["status"].get("containsSyntheticMedia"))
assert NEW in info and OLD in info, "영상 조회 실패"
ch = {info[v]["snippet"]["channelId"] for v in (NEW, OLD)}
assert len(ch) == 1 and info[NEW]["snippet"]["channelTitle"] == "가계부 졸업한 한팀장", "채널이 다르다 — 중단"
up.thumbnails().set(videoId=NEW, media_body=MediaFileUpload(THUMB, mimetype="image/png")).execute()
print("썸네일 ok")
st = info[NEW]["status"]
body = {"id": NEW, "status": {"privacyStatus": st["privacyStatus"], "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False,
                               "embeddable": st.get("embeddable", True), "license": st.get("license", "youtube"), "publicStatsViewable": st.get("publicStatsViewable", True)}}
mg.videos().update(part="status", body=body).execute()
print("합성 표시 False 보냄")
if "--delete-old" in sys.argv:
    mg.videos().delete(id=OLD).execute()
    print("1판 삭제:", OLD)
    left = mg.videos().list(part="id", id=OLD).execute().get("items")
    print("삭제 확인:", "남아 있음" if left else "없음")
