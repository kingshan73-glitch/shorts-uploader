"""선생님 말씀 귀 쫑긋 이벤트 4탄(역사 영상관 업데이트 기념) 쇼츠 업로드 CSV — 해냄이.
근거 shorts-content/outputs/귀쫑긋이벤트4탄_쇼츠_20261227/대본.md
사용: python make_csv_earevent4_1227.py <videos/ 폴더 안 파일 이름>
"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

here = Path(__file__).resolve().parent
mp4 = sys.argv[1]
assert Path(mp4).name == mp4 and mp4.endswith(".mp4") and (here / "videos" / mp4).is_file(), mp4

title = "역사 수업 영상, 또 찾고 계세요? | 해냄에듀 선생님 말씀 귀 쫑긋 이벤트 4탄 #Shorts"

desc = """역사 수업에 쓸 영상, 이제 교과서 목차대로 찾아보세요.
해냄에듀 역사 영상관에 중학 역사1·2, 한국사1·2, 역사로 탐구하는 현대 세계까지 모두 5,459편을 모았습니다. (2026년 12월 27일 기준)
업데이트를 기념해, 선생님께서 수업에서 영상을 어떻게 쓰시는지 귀를 쫑긋 세우고 듣겠습니다.

▶ 참여 대상: 전국 중·고등 역사 교사 (해냄에듀 홈페이지 교사 인증 회원)
※ 교사 인증 회원이 아니거나 카카오톡 채널을 추가하지 않으시면 추첨에서 자동으로 제외됩니다.
▶ 참여 기간: 2026년 12월 23일 ~ 12월 30일 오후 6시
▶ 선물: 추첨 50명, 네이버페이 5,000원 쿠폰
▶ 당첨 발표: 2027년 1월 4일 (개별 연락)

■ 참여 방법
1. 카카오톡에서 「해냄에듀 역사」 채널 추가
2. 받은 메시지의 [응모하기] 누르기 (이미 추가하신 분은 여기부터)
3. 소식글에 있는 주소 누르기
4. 설문 작성 후 제출

■ 여쭤보는 것 5가지
1. 수업에서 영상을 활용하는 목적
2. 한 학기 수업 중 영상을 활용하는 비중
3. 학생들에게 보여 주기 좋은 영상 길이
4. 선호하는 영상 활용 수업 자료의 형태
5. 자주 활용하거나 시청하는 역사 유튜브 채널

▶ 이벤트 자세히 보기: https://www.hnedu.co.kr/customer/event.php?ptype=view&idx=9163&code=event&utm_source=youtube&utm_medium=shorts&utm_campaign=history_ear_event4
▶ 카카오톡 채널 「해냄에듀 역사」: http://pf.kakao.com/_TsuiG

#해냄에듀 #역사교사 #역사수업 #수업자료 #한국사"""

tags = "해냄에듀;역사교사;역사수업;중학역사;한국사;역사로탐구하는현대세계;역사영상;교사이벤트;수업자료;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = here / "videos_earevent4_1227.csv"
assert not out.exists(), "이미 있음 — 덮어쓰면 업로드 기록이 사라진다"
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print("ok", out.name, len(title))
