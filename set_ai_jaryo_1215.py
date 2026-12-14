"""자료 가져가: 비공개 유지 확인 + AI 사용 예"""
import csv, sys, time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
row = next(csv.DictReader(open("videos_jaryo_1215.csv", encoding="utf-8-sig"))); vid = row["video_id"]
yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_manage.json"))
get = lambda: yt.videos().list(part="snippet,status,processingDetails,contentDetails", id=vid).execute()["items"][0]
v = get(); st = v["status"]; assert st["privacyStatus"] == "private" and "publishAt" not in st
yt.videos().update(part="status", body={"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
    "embeddable": st["embeddable"], "license": st["license"], "publicStatsViewable": st["publicStatsViewable"], "containsSyntheticMedia": True}}).execute()
for _ in range(20):
    v = get(); p = v.get("processingDetails", {}).get("processingStatus")
    if p == "succeeded": break
    time.sleep(8)
print(vid, v["snippet"]["channelTitle"], v["status"]["privacyStatus"], p, v["contentDetails"]["duration"],
      "제목", v["snippet"]["title"] == row["title"], "설명", v["snippet"]["description"] == row["description"], "태그", sorted(v["snippet"].get("tags", [])) == sorted(row["tags"].split(";")))
