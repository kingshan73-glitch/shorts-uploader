# EP1~9 설명란·1화 댓글·재생목록 설명의 크몽 줄에 가격을 넣는다(사이트 설정 KMONG_PRICE 에서 읽음, 이미 있으면 건너뜀)
import re, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
cfg = open(r"D:/Claude/kinghama/life/ebook/build/site_config.py", encoding="utf-8").read()
PRICE = re.search(r'^KMONG_PRICE\s*=\s*"([^"]+)"', cfg, re.M).group(1)
OLD, NEW = "크몽 판매 중 ▶", f"크몽 판매 중({PRICE}) ▶"
IDS = ["FP97Jei4MaQ", "dOAT9DV78qs", "FCr6LvK33pA", "yZGbcrYYecI", "JW0C4aHoRGw", "xk-vw3x_foU", "DP0ukxPDVJo", "Mr5S4m6hU7I", "93_T5yIe7-k"]
y = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_kingshan73_manage.json"))
assert y.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["customUrl"] == "@jongsoohan7966"
for v in y.videos().list(part="snippet", id=",".join(IDS)).execute()["items"]:
    s = v["snippet"]
    if OLD not in s["description"]:
        print(v["id"], "skip"); continue
    body = {"id": v["id"], "snippet": {"title": s["title"], "description": s["description"].replace(OLD, NEW), "tags": s.get("tags", []), "categoryId": s["categoryId"], "defaultLanguage": s.get("defaultLanguage", "ko")}}
    y.videos().update(part="snippet", body=body).execute(); print(v["id"], "desc ok")
for t in y.commentThreads().list(part="snippet", videoId="FP97Jei4MaQ", maxResults=20).execute()["items"]:
    c = t["snippet"]["topLevelComment"]
    if c["snippet"].get("authorChannelUrl", "").endswith("@jongsoohan7966") and OLD in c["snippet"]["textOriginal"]:
        y.comments().update(part="snippet", body={"id": c["id"], "snippet": {"textOriginal": c["snippet"]["textOriginal"].replace(OLD, NEW)}}).execute(); print("comment ok")
p = y.playlists().list(part="snippet", id="PLTO5SEudfKZc").execute()["items"][0]["snippet"]
if OLD in p["description"]:
    y.playlists().update(part="snippet", body={"id": "PLTO5SEudfKZc", "snippet": {"title": p["title"], "description": p["description"].replace(OLD, NEW), "defaultLanguage": "ko"}}).execute(); print("playlist ok")
