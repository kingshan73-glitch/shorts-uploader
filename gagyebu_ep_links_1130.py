# 쇼츠 15편 설명란·1화 고정 댓글의 사이트 링크에 ?ep=N 을 붙인다(편별 유입 계측). 기본은 미리보기(읽기만), --apply 일 때만 고친다.
# 크몽 직접 링크는 그대로 둔다 — /go/kmong 은 사이트 안에서 누른 이동만 세므로 설명란에 넣어도 집계되지 않는다.
import csv, glob, json, os, re, sys, datetime as dt
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
APPLY = "--apply" in sys.argv
BACKUP = r"D:/Claude/kinghama/life/outputs/promo_20261129/ep_links_backup"
URL = re.compile(r"https://gagyebu-guide\.vercel\.app[^\s)」]*")

def tag(url, n):
    base, _, frag = url.partition("#")
    path, _, query = base.partition("?")
    parts = [p for p in query.split("&") if p and not p.startswith("ep=")] + [f"ep={n}"]
    return path + "?" + "&".join(parts) + ("#" + frag if frag else "")

# 편 번호·영상 ID 는 업로드 CSV(원천)에서 읽는다
eps = {}
for f in sorted(glob.glob(os.path.join(HERE, "videos_gagyebu_series_ep*.csv"))):
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        if r.get("video_id"):
            eps[r["video_id"]] = int(re.match(r"EP(\d+)", r["file"]).group(1))
assert len(set(eps.values())) == len(eps), "편 번호 중복"
y = build("youtube", "v3", credentials=Credentials.from_authorized_user_file(os.path.join(HERE, "token_kingshan73_manage.json")))
assert y.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["customUrl"] == "@jongsoohan7966"
vids = {v["id"]: v for v in y.videos().list(part="snippet,status", id=",".join(eps)).execute()["items"]}
print(f"CSV {len(eps)}편, 조회 {len(vids)}편, 모드 {'적용' if APPLY else '미리보기'}")
first = next(i for i, n in eps.items() if n == 1)
comments = [t["snippet"]["topLevelComment"] for t in y.commentThreads().list(part="snippet", videoId=first, maxResults=50).execute()["items"]]
comments = [c for c in comments if c["snippet"].get("authorChannelUrl", "").endswith("@jongsoohan7966")]
if APPLY:
    os.makedirs(BACKUP, exist_ok=True)
    with open(os.path.join(BACKUP, f"before_{dt.datetime.now():%Y%m%d_%H%M%S}.json"), "w", encoding="utf-8", newline="\n") as b:
        json.dump({"videos": list(vids.values()), "comments": comments}, b, ensure_ascii=False, indent=1)
for vid, n in sorted(eps.items(), key=lambda e: e[1]):
    if vid not in vids:
        print(f"EP{n} {vid} 조회 안 됨"); continue
    v = vids[vid]; s = v["snippet"]; st = v["status"]
    new = URL.sub(lambda m: tag(m.group(0), n), s["description"])
    print(f"EP{n} {vid} {st['privacyStatus']} {st.get('publishAt','')} 바뀜={new != s['description']} 링크={len(URL.findall(s['description']))} 글자={len(new)}")
    for a, b in zip(URL.findall(s["description"]), URL.findall(new)):
        print("   ", a, "→", b)
    if APPLY and new != s["description"]:
        sn = {"title": s["title"], "description": new, "tags": s.get("tags", []), "categoryId": s["categoryId"]}
        sn.update({k: s[k] for k in ("defaultLanguage", "defaultAudioLanguage") if k in s})
        y.videos().update(part="snippet", body={"id": vid, "snippet": sn}).execute(); print("    적용")
for c in comments:
    o = c["snippet"]["textOriginal"]; new = URL.sub(lambda m: tag(m.group(0), 1), o)
    print("EP1 댓글 바뀜=", new != o, URL.findall(o), "→", URL.findall(new))
    if APPLY and new != o:
        y.comments().update(part="snippet", body={"id": c["id"], "snippet": {"textOriginal": new}}).execute(); print("    적용")
