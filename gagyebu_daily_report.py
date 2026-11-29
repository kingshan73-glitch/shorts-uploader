# 가계부 쇼츠 15편 일일 보고(읽기 전용) — 편별 조회·좋아요·댓글(실시간) + 시청 지속률·평균 시청(분석, 1~2일 늦음)
# ※ 예약 작업으로 등록하지 않는다 — 정기 수집·판정은 kings-story shorts-ops(collect-shorts.mjs·run-ai.mjs, ai-class 세션 담당, 11-29 분담). 이 파일은 수동 점검용.
# 결과: life/outputs/youtube_auto_plan_20261129/일지/YYYY-MM-DD.md  (운영안: 같은 폴더 가계부쇼츠_자동운영안.md)
# 판정 규칙(운영안 4절): 공개 72시간 전 편은 판단 안 함 · 조회보다 지속률 먼저.
import csv, datetime as dt, glob, os, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"D:/Claude/kinghama/life/outputs/youtube_auto_plan_20261129/일지"
# 편 목록은 업로드 CSV(원천)에서 읽는다
eps = []
for f in sorted(glob.glob(os.path.join(HERE, "videos_gagyebu_series_ep*.csv"))):
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        if r.get("video_id"):
            eps.append((r["file"][:4], r["video_id"], r["title"].split(" | ")[0]))
c = Credentials.from_authorized_user_file(os.path.join(HERE, "token_kingshan73_manage.json"))
y = build("youtube", "v3", credentials=c)
a = build("youtubeAnalytics", "v2", credentials=c)
assert y.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["customUrl"] == "@jongsoohan7966"
ids = [e[1] for e in eps]
info = {}
for i in range(0, len(ids), 50):
    for v in y.videos().list(part="statistics,status", id=",".join(ids[i:i + 50])).execute()["items"]:
        info[v["id"]] = v
today = dt.date.today()
ana = {}
r = a.reports().query(ids="channel==MINE", startDate="2026-11-29", endDate=str(today), metrics="views,averageViewPercentage,averageViewDuration,subscribersGained",
                      dimensions="video", filters="video==" + ",".join(ids)).execute()
for row in r.get("rows", []) or []:
    ana[row[0]] = row[1:]
now = dt.datetime.now(dt.timezone.utc)
lines = [f"# 가계부 쇼츠 일지 {today}", "", "| 편 | 상태 | 조회 | 좋아요 | 댓글 | 지속률(분석) | 평균 시청 | 구독+ | 판정 |", "|---|---|---|---|---|---|---|---|---|"]
for ep, vid, t in eps:
    v = info.get(vid)
    if not v:
        lines.append(f"| {ep} | 없음 | | | | | | | 확인 필요 |"); continue
    st, s = v["status"], v["statistics"]
    pub = st.get("publishAt")
    if st["privacyStatus"] != "public":
        lines.append(f"| {ep} | 예약 {pub[:10] if pub else st['privacyStatus']} | | | | | | | — |"); continue
    an = ana.get(vid)
    pct = f"{an[1]:.1f}%" if an else "집계 전"
    dur = f"{an[2]:.0f}초" if an else ""
    sub = f"{an[3]}" if an else ""
    lines.append(f"| {ep} | 공개 | {s.get('viewCount')} | {s.get('likeCount')} | {s.get('commentCount')} | {pct} | {dur} | {sub} | 72시간 뒤 판단 |")
lines += ["", "- 분석 수치(지속률·평균 시청·구독)는 유튜브 집계가 1~2일 늦다. 조회·좋아요·댓글은 지금 값.",
          "- 판정은 공개 72시간 뒤부터, 조회보다 지속률 먼저(운영안 4절). 크몽 판매·사이트 이동은 아직 계측 없음."]
os.makedirs(OUT, exist_ok=True)
p = os.path.join(OUT, f"{today}.md")
open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(p); print("\n".join(lines[:6]))
