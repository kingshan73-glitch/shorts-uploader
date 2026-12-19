"""선생님 말씀 귀 쫑긋 이벤트 3탄 쇼츠 업로드 CSV — 해냄이."""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름

title = "역사 선생님, 어떤 자료가 필요하세요? | 해냄에듀 선생님 말씀 귀 쫑긋 이벤트 3탄 #Shorts"

desc = """역사 선택 과목 수업, 어떤 자료가 필요하고 무엇이 어려우신가요?
해냄에듀가 귀를 쫑긋 세우고 듣겠습니다. 들려주신 말씀은 더 나은 수업 자료로 보답하겠습니다.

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

■ 여쭤보는 것 4가지
1. 역사 선택 과목의 학기별 편성
2. 기본 자료 외에 필요한 자료
3. 선택 과목의 평가 방식
4. 고교학점제에서 역사 선택 과목을 운영할 때 어려운 점

▶ 이벤트 자세히 보기: https://www.hnedu.co.kr/customer/event.php?ptype=view&idx=9086&code=event&utm_source=youtube&utm_medium=shorts&utm_campaign=history_ear_event3
▶ 카카오톡 채널 「해냄에듀 역사」: http://pf.kakao.com/_TsuiG

#해냄에듀 #역사교사 #역사로탐구하는현대세계 #고교학점제"""

tags = "해냄에듀;역사교사;고등역사;역사로탐구하는현대세계;역사선택과목;고교학점제;교사이벤트;수업자료;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = Path(__file__).with_name("videos_earevent3_1219.csv")
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print(out, len(title))
