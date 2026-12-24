"""리플레이 전래동화 쇼츠 새 판(아기 돼지 삼 형제) 업로드 CSV — 해냄이.
근거 shorts-content/outputs/리플레이전래동화_아기돼지_쇼츠_20261224/대본.md"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).parent
mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름
assert (here / "videos" / mp4).exists(), mp4

title = "아기 돼지가 유죄라고요? | 숲속 재판으로 여는 중학교 도덕 수업 #Shorts"

desc = """지붕 위 발소리를 들은 셋째 돼지는 굴뚝 아래 솥에 물을 끓였고, 굴뚝을 내려오던 늑대가 그 솥에 빠졌습니다. 셋째 돼지의 행동, 정당방위였을까요?
해냄에듀 「리플레이 전래동화」 활동지에서는 '늑대가 결국 죽었다면'이라는 조건을 더해, 모둠별로 역할을 나누어 '숲속 재판'을 열고 판결문까지 써 봅니다.

✔ 리플레이 전래동화 애니메이션 극장: 해냄에듀 중학교 도덕 ①·② 단원과 이어지는 전래동화 25편, 한 편에 1~2분
✔ 「아기 돼지 삼 형제」는 도덕 ② '갈등과 폭력의 평화적 해결' 단원과 이어집니다
✔ 활동지는 한글 파일이라 필요한 부분만 골라 고쳐 쓰셔도 좋습니다(내려받기는 해냄에듀 로그인 필요)

▶ 애니메이션 극장: https://replay.hnedu.ai.kr/
▶ 자료 안내: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=9148&page=1&code=sharing
▶ 활동지 자료집(PDF·한글 파일): https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=7782&page=1&code=sharing

#중학교도덕 #도덕수업 #아기돼지삼형제 #수업자료 #해냄에듀"""

tags = "해냄에듀;중학교도덕;도덕수업;리플레이전래동화;아기돼지삼형제;정당방위;모의재판;전래동화;수업자료;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = here / (sys.argv[2] if len(sys.argv) > 2 else "videos_pigs_1224.csv")
# "x" = 이미 있으면 실패 — 덮어쓰면 업로드 기록이 사라진다
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
