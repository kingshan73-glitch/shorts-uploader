"""도덕 수업 해냄 자료집 세 가지(철학 소설·그림책 여행·리플레이 전래동화) 쇼츠 업로드 CSV — 해냄이.
근거 shorts-content/outputs/도덕자료집_쇼츠_20261228/대본.md
사용: python make_csv_moralbooks_1228.py <videos/ 폴더 안 파일 이름> [새 CSV 이름]
"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).resolve().parent
mp4 = sys.argv[1]
assert Path(mp4).name == mp4 and mp4.endswith(".mp4") and (here / "videos" / mp4).is_file(), mp4

title = "게임 캐릭터도 친구일까요? | 중학교 도덕 수업 자료집 세 가지, 한글 파일로 #Shorts"

desc = """"온라인 게임 속 캐릭터와 친구가 될 수 있는가?"
해냄에듀 「철학 소설로 도덕 수업 해냄」 자료집의 토론 연습 문제에 실제로 나오는 질문입니다.
중학교 도덕 수업에 쓰실 수 있는 '도덕 수업 해냄' 자료집 세 가지를 PDF와 한글 파일로 올려 두었습니다. 필요한 활동만 골라 우리 반에 맞게 고쳐 쓰셔도 좋습니다.

✔ 철학 소설로 도덕 수업 해냄: 창작 소설을 읽고 질문을 만들어 토론하는 철학적 탐구공동체 수업
✔ 그림책 여행으로 도덕 수업 해냄(도덕 ①·②): 해냄에듀 도덕 교과서에 수록된 단원별 그림책 활용 수업
✔ 리플레이 전래동화: 조건을 바꿔 전래동화를 다시 읽는 활동지. 동화 줄거리를 담은 1~2분 애니메이션도 함께 보실 수 있습니다

▶ 받는 곳: 해냄에듀 홈페이지 > 선생님 자료실 > 수업 자료 나눔에서 '도덕 수업 해냄' 검색 (내려받기는 로그인 필요)
▶ 철학 소설: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=7780&code=sharing
▶ 그림책 여행: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=7781&code=sharing
▶ 리플레이 전래동화: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=7782&code=sharing
▶ 전래동화 애니메이션 안내: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=9148&code=sharing

#중학교도덕 #도덕수업 #토론수업 #수업자료 #해냄에듀"""

tags = "해냄에듀;중학교도덕;도덕수업;도덕수업해냄;토론수업;철학소설;그림책수업;활동지;수업자료;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000
desc = desc.replace(" > ", " → ")
assert "<" not in desc and ">" not in desc

out = here / (sys.argv[2] if len(sys.argv) > 2 else "videos_moralbooks_1228.csv")
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
