"""역사 선생님 서평 이벤트(장바구니에서 꺼낸 신간 13회) 쇼츠 업로드 CSV — 해냄이, 2026-12-05."""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

mp4 = sys.argv[1]  # videos/ 폴더 안 파일 이름

title = "역사 신간, 한 권 골라 보실래요? | 역사 선생님 서평 이벤트 #Shorts"

desc = """중·고등 역사 선생님을 위한 서평 이벤트 「장바구니에서 꺼낸 신간」 13회!
단행본 출판사들과 함께 신간 12권을 소개합니다. 이 중 한 권을 골라 신청하세요.

▶ 참여 대상: 전국 중·고등 역사 교사 (해냄에듀 홈페이지 교사 인증 회원)
▶ 신청 기간: 12월 4일 ~ 12월 10일 오후 6시
▶ 추첨 인원: 총 65명 (11종 권당 5명, 1종 10명)
▶ 당첨 발표: 12월 11일 (개별 연락) · 도서 발송: 12월 14일
▶ 신청 방법: 카카오톡 「해냄에듀 역사」 채널 가입 → 받은 메시지의 [안내 및 응모] 클릭 → 소식글의 주소 클릭 → 설문폼 작성·제출
  (이미 채널 구독 중이시면 [안내 및 응모]부터)
※ 교사 미인증 회원, 채널 미가입자, 중도 탈퇴자는 추첨에서 자동 제외됩니다.

■ 서평 안내
1,500자 이상 · 1월 15일 오후 6시까지
알라딘·예스24·교보문고에 서평을 올린 뒤 카카오채널 메시지로 링크를 보내 주세요(교보문고는 아이디 앞자리 2개도 함께).
수업 아이디어, 수업 소재, 역사 선생님께 도움이 될 내용 — 셋 중 하나만 담아도 돼요.

▶ 이벤트 자세히 보기: https://www.hnedu.co.kr/customer/event.php?ptype=view&idx=8979&code=event

#역사수업 #역사교사 #서평이벤트 #신간 #해냄에듀"""

tags = "해냄에듀;역사수업;역사교사;서평이벤트;신간;역사책;한국사;세계사;shorts"

assert len(title) <= 100, len(title)
assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc

out = Path(__file__).with_name("videos_historyreview_1205.csv")
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, title, desc, tags, "", "", "", ""])
print(out, len(title))
