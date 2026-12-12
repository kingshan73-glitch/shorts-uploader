"""영상 하나를 비공개로 바꾼다(다른 status 값은 유지, 삭제 아님).  python set_private_one.py <video_id>"""
import sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

sys.stdout.reconfigure(encoding="utf-8")
vid = sys.argv[1]
yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_manage.json"))
v = yt.videos().list(part="snippet,status,statistics", id=vid).execute()["items"][0]
st = v["status"]
print("대상:", v["snippet"]["title"], "|", st["privacyStatus"], "|", v["statistics"])
body = {"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": st.get("madeForKids", False),
                              "embeddable": st.get("embeddable", True), "license": st.get("license", "youtube"),
                              "publicStatsViewable": st.get("publicStatsViewable", True), "containsSyntheticMedia": True}}
yt.videos().update(part="status", body=body).execute()
print(vid, yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]["privacyStatus"])
