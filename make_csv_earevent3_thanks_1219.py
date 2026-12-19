"""선생님 말씀 귀 쫑긋 이벤트 3탄 감사 편(채택률 1등) 쇼츠 업로드 CSV — 해냄이. 앞 편은 DVrkUW6qZkE."""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).parent
mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름
assert (here / "videos" / mp4).exists(), mp4

title = "채택률 1등, 선생님 덕분입니다 | 역사로 탐구하는 현대 세계 · 해냄에듀 귀 쫑긋 이벤트 3탄 #Shorts"

desc = """「역사로 탐구하는 현대 세계」 채택률 1등, 선택해 주신 선생님 덕분입니다. 고맙습니다.
※ 2027학년도 주문 부수 기준

이번에는 해냄에듀가 귀를 쫑긋 세우고 듣겠습니다. 필요한 자료도, 어려운 점도 편하게 들려주세요.
들려주신 말씀은 더 나은 수업 자료로 보답하겠습니다.

▶ 참여 대상: 전국의 고등 역사 교사 (해냄에듀 홈페이지 교사 인증 회원)
※ 교사 인증 회원이 아니면 추첨에서 자동으로 제외됩니다.
▶ 참여 기간: 2026년 12월 15일 ~ 12월 24일 오후 6시
▶ 선물: 추첨 50명, 네이버페이 쿠폰 5,000원
▶ 당첨 발표: 12월 28일 (개별 연락)

■ 참여 방법
1. 카카오톡에서 「해냄에듀 역사」 채널 추가
2. 받은 메시지의 [응모하기] 누르기 (이미 추가하신 분은 여기부터)
3. 소식글에 있는 주소 누르기
4. 설문 작성 후 제출

▶ 이벤트 자세히 보기: https://www.hnedu.co.kr/customer/event.php?ptype=view&idx=9086&code=event&utm_source=youtube&utm_medium=shorts&utm_campaign=history_ear_event3_thanks
▶ 카카오톡 채널 「해냄에듀 역사」: http://pf.kakao.com/_TsuiG

#해냄에듀 #역사교사 #역사로탐구하는현대세계 #고교학점제"""

tags = "해냄에듀;역사교사;고등역사;역사로탐구하는현대세계;역사선택과목;고교학점제;교사이벤트;역사교과서;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = here / "videos_earevent3_thanks_1219.csv"
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
