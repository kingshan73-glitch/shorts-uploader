"""GW6SzKMA85U: AI 사용 예 + 태그 확인 (2026-12-13)"""
import csv, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
row = next(csv.DictReader(open("videos_haedal_teacher_1213.csv", encoding="utf-8-sig")))
vid = "GW6SzKMA85U"; assert row["video_id"] == vid
yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_manage.json"))
v = yt.videos().list(part="snippet,status", id=vid).execute()["items"][0]; st = v["status"]
yt.videos().update(part="status", body={"id": vid, "status": {"privacyStatus": st["privacyStatus"], "selfDeclaredMadeForKids": False,
    "embeddable": st["embeddable"], "license": st["license"], "publicStatsViewable": st["publicStatsViewable"], "containsSyntheticMedia": True}}).execute()
sn = v["snippet"]
yt.videos().update(part="snippet", body={"id": vid, "snippet": {"title": row["title"], "description": row["description"],
    "tags": row["tags"].split(";"), "categoryId": sn["categoryId"]}}).execute()
v = yt.videos().list(part="snippet,status", id=vid).execute()["items"][0]
print(v["status"]["privacyStatus"], "AI", v["status"].get("containsSyntheticMedia"), "tags", v["snippet"].get("tags"))
print(v["snippet"]["title"] == row["title"], v["snippet"]["description"] == row["description"])
