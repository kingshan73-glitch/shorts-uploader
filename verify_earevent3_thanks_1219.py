"""귀 쫑긋 3탄 감사 편 업로드 확인 + AI 합성 아니요 설정.  python verify_earevent3_thanks_1219.py <video_id> [--public]"""
import csv
import sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

sys.stdout.reconfigure(encoding="utf-8")
vid = sys.argv[1]
go_public = "--public" in sys.argv
yt = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_manage.json"))
v = yt.videos().list(part="snippet,status,processingDetails", id=vid).execute()["items"][0]
sn, st = v["snippet"], v["status"]
row = next(csv.DictReader(open("videos_earevent3_thanks_1219.csv", encoding="utf-8-sig")))
print("channel:", sn["channelTitle"])
print("title same:", sn["title"] == row["title"])
print("desc same:", sn["description"] == row["description"])
print("tags same:", sorted(sn.get("tags", [])) == sorted(t for t in row["tags"].split(";") if t))
print("privacy:", st["privacyStatus"], "kids:", st.get("madeForKids"), "synthetic:", st.get("containsSyntheticMedia"))
print("processing:", v.get("processingDetails", {}).get("processingStatus"))
if (vid != row["video_id"] or sn["title"] != row["title"] or sn["description"] != row["description"]
        or sorted(sn.get("tags", [])) != sorted(t for t in row["tags"].split(";") if t)):
    raise SystemExit("[중단] CSV 에 적힌 영상과 다릅니다 — 아무것도 바꾸지 않음")
if st.get("publishAt") and not go_public:
    raise SystemExit("[중단] 예약된 영상입니다 — 상태를 쓰면 예약이 풀릴 수 있어 바꾸지 않음")
body = {"id": vid, "status": {"privacyStatus": "public" if go_public else st["privacyStatus"],
                              "selfDeclaredMadeForKids": False,
                              "containsSyntheticMedia": False,
                              "embeddable": st.get("embeddable", True),
                              "license": st.get("license", "youtube"),
                              "publicStatsViewable": st.get("publicStatsViewable", True)}}
r = yt.videos().update(part="status", body=body).execute()["status"]
print("after:", r["privacyStatus"], "synthetic:", r.get("containsSyntheticMedia"))
