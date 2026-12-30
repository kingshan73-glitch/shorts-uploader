"""해냄이 시험 쇼츠 3편(2026-12-31) 업로드 CSV — 한 컷 한국지리 / 이모지 나라 퀴즈 / 알고 보면 헌법.
근거 shorts-content/outputs/<편>_쇼츠_20261231/대본-20261231-02.md
사용: python make_csv_test3_1231.py <geo|emoji|law> <videos/ 폴더 안 파일 이름>
"""
import csv
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

V = {
    "geo": dict(
        title="서울 잠실이 원래 섬이었다고요? 석촌호수가 거기 있는 까닭 | 한 컷 한국지리 #Shorts",
        desc="""잠실은 한강 속에 있던 섬, 잠실도였습니다.
1971년 섬 남쪽 물길을 메워 육지와 잇는 공사가 시작됐고, 메우지 않고 남은 물길이 지금의 석촌호수입니다.

▶ 책 보기: https://www.hnedu.co.kr/book/view.php?prdcode=2603160001

✔ 『한 컷 한국지리』(해냄에듀, 2026)
✔ 우리 땅 이야기 143가지
✔ 사진 한 쪽, 글 한 쪽 구성이라 수업 첫머리에 한 장씩 펼쳐 보기 좋습니다

영상 속 지도는 이해를 돕기 위해 모양을 단순하게 그린 약도입니다.

#한국지리 #지리수업 #잠실 #석촌호수 #해냄에듀""",
        tags="해냄에듀;한컷한국지리;한국지리;지리수업;잠실;석촌호수;잠실도;한강;지리책;shorts"),
    "emoji": dict(
        title="이모지만 보고 어느 나라인지 맞혀 보세요! 사막·돛단배·낙타 | 수업용 지리 게임 #Shorts",
        desc="""이모지 힌트 세 개로 나라를 맞히는 수업용 게임 「이거 제 이모지야」입니다.
설치와 로그인 없이 바로 시작합니다.

▶ 게임 바로가기가 있는 자료실 글: https://www.hnedu.co.kr/teacher/sharing.php?ptype=view&idx=9144&code=sharing

✔ 이모지 자기소개 퀴즈: 힌트를 하나씩 보며 반 전체가 함께 맞힙니다
✔ 이모지 캐치마인드: 학생이 국기와 글자 없이, 이모지 최대 5개로 문제를 냅니다

영상 끝의 마지막 문제, 어느 나라일까요? 댓글로 답을 남겨 주세요.

#지리수업 #사회수업 #수업게임 #나라퀴즈 #해냄에듀""",
        tags="해냄에듀;이모지퀴즈;나라퀴즈;지리수업;사회수업;수업게임;게이미피케이션;세계지리;수업자료;shorts"),
    "law": dict(
        title="청소년이 탄산음료를 마시면 징역 1년 이하? 상상 속의 법으로 배우는 헌법 | 알고 보면 헌법 #Shorts",
        desc="""「청소년이 탄산음료를 마시면 1년 이하의 징역에 처한다.」 실제 법이 아니라, 책에 나오는 상상 속의 법입니다.
재판에 적용할 법이 헌법에 어긋나는지가 문제 될 때 법원은 헌법재판소에 위헌 법률 심판을 제청할 수 있고, 위헌 결정이 나면 그 조항은 효력을 잃습니다.

▶ 책 보기: https://www.hnedu.co.kr/book/view.php?prdcode=2604210001

✔ 『알고 보면 헌법』(전국사회교사모임 지음, 해냄에듀, 2026)
✔ 헌법재판소와 위헌 법률 심판을 수업에서 이야기로 풀 때 열어 보기 좋습니다

#헌법 #사회수업 #위헌법률심판 #헌법재판소 #해냄에듀""",
        tags="해냄에듀;알고보면헌법;헌법;사회수업;위헌법률심판;헌법재판소;전국사회교사모임;민주시민교육;청소년도서;shorts"),
}

here = Path(__file__).resolve().parent
if len(sys.argv) != 3 or sys.argv[1] not in V:
    sys.exit(__doc__)
key, mp4 = sys.argv[1:]
v = V[key]
assert Path(mp4).name == mp4 and mp4.endswith(".mp4") and (here / "videos" / mp4).is_file(), mp4
assert mp4.startswith({"geo": "한컷한국지리_", "emoji": "이모지나라퀴즈-", "law": "알고보면헌법_"}[key]), "편과 파일이 다르다"
assert len(v["title"]) <= 100, len(v["title"])
assert len(v["desc"].encode("utf-8")) <= 5000
assert not set("<>") & set(v["title"] + v["desc"])

out = here / f"videos_test3_{key}_1231.csv"
# 이미 있으면 여기서 멈춘다 — 덮어쓰면 업로드 기록이 사라진다
with open(out, "x", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([mp4, v["title"], v["desc"], v["tags"], "", "", "", ""])
print("ok", out.name, len(v["title"]))
