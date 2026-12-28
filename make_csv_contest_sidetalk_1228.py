"""제1회 해냄 청소년 인문 사회 도서 공모전 쇼츠(수업 중 옆길로 샌 이야기) 업로드 CSV — 해냄이.
근거 shorts-content/outputs/도서공모전_옆길로샌이야기_쇼츠_20261228/대본.md
사용: python make_csv_contest_sidetalk_1228.py <videos/ 폴더 안 파일 이름>
"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).resolve().parent
mp4 = sys.argv[1]
assert Path(mp4).name == mp4 and mp4.endswith(".mp4") and (here / "videos" / mp4).is_file(), mp4

title = "쌤, 그 얘기 또 해 주세요! 수업 중 옆길로 샌 이야기를 책으로 | 제1회 해냄 청소년 인문 사회 도서 공모전 #Shorts"

desc = """진도 나가다 옆길로 샌 그 이야기, 우리 반만 듣기엔 아깝지 않으세요?
제1회 해냄 청소년 인문 사회 도서 공모전에서 청소년에게 들려줄 이야기를 기다립니다.

▶ 자세히 보기·접수: https://www.hnedu.co.kr/contest/contest.php

✔ 부문: 국어 / 역사 / 사회·지리 / 도덕·윤리·철학
✔ 상금: 부문별 1명(1팀) 1,000만 원, 총 4,000만 원, 수상작은 향후 책으로 발간
✔ 대상: 중고등학교 교사, 일반인, 청소년 도서에 관심 있는 모든 분 (개인 또는 팀)
✔ 제출: 기획안 + 실 원고 50% 이상 (총 원고 A4 10pt 기준 140매±10매)
✔ 접수 마감: 2027년 2월 4일(목)
✔ 수상작 발표: 2027년 5월 10일(월)

#도서공모전 #청소년도서 #교사작가 #인문사회 #해냄에듀"""

tags = "해냄에듀;도서공모전;청소년도서;교사작가;선생님책쓰기;인문사회;원고공모;책쓰기;공모전;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000
desc = desc.replace(" > ", " → ")
assert "<" not in desc and ">" not in desc

out = here / "videos_contest_sidetalk_1228.csv"
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
