# 개인 채널 재생목록 「엑셀 가계부 → 자동화」 만들고 EP1~9 순서대로 넣기 (이미 있으면 빠진 것만 추가)
import sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
IDS = ["FP97Jei4MaQ", "dOAT9DV78qs", "FCr6LvK33pA", "yZGbcrYYecI", "JW0C4aHoRGw", "xk-vw3x_foU", "DP0ukxPDVJo", "Mr5S4m6hU7I", "93_T5yIe7-k", "1TVbtb7nf7A", "BBI4RaTFFLY", "tz3VHaDNZ5M", "2a4ajSPUzNA", "0Jx3JFhA9XM", "0ud0-ZbLZYA"]
TITLE = "엑셀 가계부 → 자동화 (15편 시리즈)"
DESC = """빈 엑셀에서 시작해 카드 문자가 몇 초 뒤 가계부에 기록되는 데까지, 한 편에 한 단계씩.
1단계 엑셀 기초(EP1~6) → 2단계 수식 자동화(EP7~12) → 3단계 카드 문자 자동 수집(EP13~15)

무료 강좌(연습 파일 포함) ▶ https://gagyebu-guide.vercel.app/
전 과정을 담은 전자책 「엑셀 가계부, 8년 쓰고 졸업했습니다」 크몽 판매 중 ▶ https://kmong.com/gig/865311"""
y = build("youtube", "v3", credentials=Credentials.from_authorized_user_file("token_kingshan73_manage.json"))
me = y.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["customUrl"]
assert me == "@jongsoohan7966", me
pl = [p for p in y.playlists().list(part="snippet", mine=True, maxResults=50).execute()["items"] if p["snippet"]["title"] == TITLE]
if pl:
    pid = pl[0]["id"]
else:
    pid = y.playlists().insert(part="snippet,status", body={"snippet": {"title": TITLE, "description": DESC, "defaultLanguage": "ko"}, "status": {"privacyStatus": "public"}}).execute()["id"]
have = [i["contentDetails"]["videoId"] for i in y.playlistItems().list(part="contentDetails", playlistId=pid, maxResults=50).execute()["items"]]
for n, vid in enumerate(IDS):
    if vid in have:
        continue
    y.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": pid, "position": n, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
items = y.playlistItems().list(part="contentDetails", playlistId=pid, maxResults=50).execute()["items"]
print("playlist", pid, "https://www.youtube.com/playlist?list=" + pid)
print("order ok" if [i["contentDetails"]["videoId"] for i in items] == IDS else "ORDER MISMATCH", len(items))
