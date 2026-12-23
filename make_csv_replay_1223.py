"""리플레이 전래동화 애니메이션 극장 쇼츠 업로드 CSV — 해냄이. 근거 shorts-content/outputs/리플레이전래동화_쇼츠_20261223/대본.md"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).parent
mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름
assert (here / "videos" / mp4).exists(), mp4

title = "거북이 우승, 무효 아닌가요? | 토끼와 거북이로 여는 중학교 도덕 수업 #Shorts"

desc = """중학교 도덕 수업을 시작할 때 1~2분이면 볼 수 있는 전래동화 애니메이션입니다.
「토끼와 거북이」는 '정의로운 사회의 모습' 단원에서 "이 경주를 공정하다고 볼 수 있을까?"라는 질문으로 이어집니다.

✔ 리플레이 전래동화 애니메이션 극장: 해냄에듀 중학교 도덕 ①·② 단원과 이어지는 전래동화 25편
✔ 전자 칠판에 띄우고 학생들과 함께 보신 뒤, 동화별 활동지로 이야기를 이어 가시면 됩니다
✔ 활동지는 한글 파일이라 필요한 부분만 골라 고쳐 쓰셔도 좋습니다(내려받기는 해냄에듀 로그인 필요)

▶ 애니메이션 극장: https://replay.hnedu.ai.kr/
▶ 자료 안내: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=9148&page=1&code=sharing
▶ 활동지 자료집(PDF·한글 파일): https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=7782&page=1&code=sharing

#중학교도덕 #도덕수업 #토끼와거북이 #수업자료 #해냄에듀"""

tags = "해냄에듀;중학교도덕;도덕수업;도덕수업해냄;리플레이전래동화;토끼와거북이;전래동화;수업자료;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = here / "videos_replay_1223.csv"
# "x" = 이미 있으면 실패 — 덮어쓰면 업로드 기록이 사라진다
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
