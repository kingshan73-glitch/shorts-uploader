# 쇼츠 설명란·댓글 링크는 눌리지 않을 수 있다(2023-08 유튜브 변경) → 1) 채널 소개글에 링크 2) 15편 설명란·1화 댓글에 '검색어' 한 줄
import re, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
cfg = open(r"D:/Claude/kinghama/life/ebook/build/site_config.py", encoding="utf-8").read()
PRICE = re.search(r'^KMONG_PRICE\s*=\s*"([^"]+)"', cfg, re.M).group(1)
KURL = re.search(r'^KMONG_URL\s*=\s*"([^"]+)"', cfg, re.M).group(1)
SEARCH = "※ 쇼츠에서는 링크가 눌리지 않을 수 있어요 → 크몽에서 「엑셀 가계부 12달 서식」 검색, 또는 채널 소개의 링크"
IDS = ["FP97Jei4MaQ", "dOAT9DV78qs", "FCr6LvK33pA", "yZGbcrYYecI", "JW0C4aHoRGw", "xk-vw3x_foU", "DP0ukxPDVJo", "Mr5S4m6hU7I", "93_T5yIe7-k",
       "1TVbtb7nf7A", "BBI4RaTFFLY", "tz3VHaDNZ5M", "2a4ajSPUzNA", "0Jx3JFhA9XM", "0ud0-ZbLZYA"]
CH_DESC = f"""엑셀 가계부 8년, 코딩 0 — 빈 엑셀에서 시작해 카드 문자가 몇 초 뒤 가계부에 기록되는 데까지 한 편에 한 단계씩 보여 드립니다.

▶ 시리즈 「엑셀 가계부 → 자동화」 15편: https://www.youtube.com/playlist?list=PLTO5SEudfKZc
▶ 무료 강좌(연습용·완성본 엑셀 파일): https://gagyebu-guide.vercel.app/
▶ 전자책 「엑셀 가계부, 8년 쓰고 졸업했습니다」 크몽 판매 중({PRICE}): {KURL}"""
y = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_kingshan73_manage.json"))
ch = y.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
assert y.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["customUrl"] == "@jongsoohan7966"
bs = ch["brandingSettings"]; bs.setdefault("channel", {})
bs["channel"]["description"] = CH_DESC
bs["channel"]["keywords"] = '엑셀가계부 가계부 엑셀 자동가계부 "엑셀 가계부 양식" 가계부쓰기'
y.channels().update(part="brandingSettings", body={"id": ch["id"], "brandingSettings": bs}).execute(); print("channel desc ok")
for v in y.videos().list(part="snippet", id=",".join(IDS)).execute()["items"]:
    s = v["snippet"]
    if SEARCH in s["description"]:
        print(v["id"], "skip"); continue
    d = re.sub(r"(크몽 판매 중\([^)]*\) ▶ \S+)", r"\1\n" + SEARCH, s["description"], count=1)
    if d == s["description"]:
        print(v["id"], "NO KMONG LINE"); continue
    y.videos().update(part="snippet", body={"id": v["id"], "snippet": {"title": s["title"], "description": d, "tags": s.get("tags", []), "categoryId": s["categoryId"], "defaultLanguage": s.get("defaultLanguage", "ko")}}).execute(); print(v["id"], "ok")
for t in y.commentThreads().list(part="snippet", videoId="FP97Jei4MaQ", maxResults=20).execute()["items"]:
    c = t["snippet"]["topLevelComment"]
    if c["snippet"].get("authorChannelUrl", "").endswith("@jongsoohan7966") and SEARCH not in c["snippet"]["textOriginal"]:
        y.comments().update(part="snippet", body={"id": c["id"], "snippet": {"textOriginal": c["snippet"]["textOriginal"].rstrip() + "\n\n" + SEARCH}}).execute(); print("comment ok")
