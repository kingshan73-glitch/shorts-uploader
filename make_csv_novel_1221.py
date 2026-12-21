"""국어 교과서가 선택한 중학교 소설 읽기 쇼츠 업로드 CSV — 해냄이. 근거 shorts-content/outputs/중학교소설읽기_쇼츠_20261221/대본.md"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).parent
mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름
assert (here / "videos" / mp4).exists(), mp4

title = "중학교 국어 교과서 속 소설, 몇 편일까요? | 국어 교과서가 선택한 중학교 소설 읽기 #Shorts"

desc = """2022 개정 중학교 국어 교과서 10종에 실린 소설은 모두 45편(중1 16편 · 중2 16편 · 중3 13편)입니다.
전국국어교사모임이 기획하고 엮은 「국어 교과서가 선택한 중학교 소설 읽기」 중1~중3 전 6권으로 만나 보세요.

✔ 이번에 나온 중3 편: 「자물쇠를 채우지 않은 날」 「모두 깜언」 「옹고집전」 「박씨전」 등 13편
✔ 작품마다 중학생 눈높이에 맞는 쉬운 해설과 활동 수록
✔ 혼자 읽기에도, 독서 토론·창의적 체험 활동 시간에도 좋아요

▶ 활동지·예시 답안은 해냄에듀 홈페이지 도서 상세페이지에서 받을 수 있어요.
중3 첫째 권: https://www.hnedu.co.kr/book/view.php?prdcode=2612160001
중3 둘째 권: https://www.hnedu.co.kr/book/view.php?prdcode=2612160002

▶ 책 소개 영상: https://www.youtube.com/watch?v=GRFrtdFQc28

#중학교국어 #소설읽기 #국어교과서 #독서토론 #해냄에듀"""

tags = "해냄에듀;중학교소설읽기;국어교과서가선택한중학교소설읽기;중학교국어;국어교과서;소설읽기;독서토론;전국국어교사모임;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = here / "videos_novel_1221.csv"
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
