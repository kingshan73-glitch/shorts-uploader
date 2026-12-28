#!/usr/bin/env python3
"""쇼츠 시리즈 옛 편수 문구 → 21편(1회용, 2026-12-28 준비). 기본은 미리보기, --apply 로 반영.

1) 공개된 EP20·21 을 시리즈 재생목록 끝에 추가 — 12/30·1/2 각각 돌린다
2) EP20·21 이 모두 공개된 뒤에만: 재생목록 제목·설명, 쇼츠 EP1~19 설명, EP15 「완결」 표기 삭제, 채널 소개(+en_US 번역), EP1 고정 댓글
이미 반영된 것은 건너뛰므로 중간에 끊기면 그대로 다시 실행한다. 대조 기준은 늘 그 단계(공개된 새 편 수)의 첫 백업이라,
앞 실행이 잘못 바꾼 값이나 그 사이 손으로 고친 값도 「다름」으로 나온다.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import sys
import time

import gagyebu_long_upload_1202 as base

PLAYLIST = "PLTO5SEudfKZc"
FIRST19 = ["FP97Jei4MaQ", "dOAT9DV78qs", "FCr6LvK33pA", "yZGbcrYYecI", "JW0C4aHoRGw",
           "xk-vw3x_foU", "DP0ukxPDVJo", "Mr5S4m6hU7I", "93_T5yIe7-k", "XJqAxfEbd5Q",
           "7hhrTZ3DTkg", "mwW4bEnfECI", "2a4ajSPUzNA", "0Jx3JFhA9XM", "0ud0-ZbLZYA",
           "kB17OC4mBeI", "rlEbLKAjYoU", "gbwQ00aTZDo", "d42YkZ-OWP4"]
ADD = ["dmXjt_i1SlQ", "k9EfKvfzEZo"]  # EP20, EP21
ALL = FIRST19 + ADD
COMMENT_VIDEO, COMMENT_ID = "FP97Jei4MaQ", "Ugx3tF_hS3v2eR-goYV4AaABAg"

SERIES = "시리즈 「엑셀 가계부 → 자동화」 "
VIDEO_SWAP = [(SERIES + "19편", SERIES + "21편")]
PL_TITLE_SWAP = [("(19편 시리즈)", "(21편 시리즈)")]
PL_DESC_SWAP = [("플러스 추가 기능(EP16~19)", "플러스 추가 기능(EP16~21)")]
CHANNEL_SWAP = [(SERIES + "15편", SERIES + "21편")]
COMMENT_SWAP = [(SERIES + "15편", SERIES + "21편")]
COMMENT_DROP = "다음 화(EP2)는 12월 2일 저녁 7시에 올라옵니다.\n\n"
DONE_VIDEO = "0ud0-ZbLZYA"  # EP15 — 뒤에 플러스 편이 이어져 「완결」 표기를 뺀다(2026-12-28 팀장)
DONE_TITLE, DONE_DESC = "(완결)", " 시리즈 완결."
BACKUP = base.HERE / "backup_series21_0102"
SNIPPET_KEYS = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")


def swap(text: str, pairs: list[tuple[str, str]], where: str) -> str:
    """옛 문구가 정확히 1곳이면 바꾸고, 이미 새 문구 1곳뿐이면 그대로. 그 밖은 멈춘다."""
    for old, new in pairs:
        found = (text.count(old), text.count(new))
        if found == (1, 0):
            text = text.replace(old, new)
        elif found != (0, 1):
            raise SystemExit(f"[오류] 바꿀 문구 개수가 예상과 다릅니다: {where} (옛 {found[0]}, 새 {found[1]})")
    return text


def drop(text: str, old: str, where: str) -> str:
    if text.count(old) > 1:
        raise SystemExit(f"[오류] 뺄 문구가 여러 곳입니다: {where}")
    return text.replace(old, "")


def new_desc(text: str, vid: str) -> str:
    text = swap(text, VIDEO_SWAP, vid)
    return drop(text, DONE_DESC, vid) if vid == DONE_VIDEO else text


def new_title(text: str, vid: str) -> str:
    return drop(text, DONE_TITLE, vid) if vid == DONE_VIDEO else text


def read_videos(yt, ids: list[str]) -> dict:
    return {v["id"]: v for v in yt.videos().list(part="snippet,status,localizations", id=",".join(ids)).execute()["items"]}


def read_order(yt) -> list[str]:
    return [i["contentDetails"]["videoId"] for i in base.playlist_items(yt, PLAYLIST)]


def read_playlist(yt) -> dict:
    return yt.playlists().list(part="snippet,status,localizations", id=PLAYLIST).execute()["items"][0]


def read_channel(yt, channel_id: str) -> dict:
    return yt.channels().list(part="brandingSettings,localizations", id=channel_id).execute()["items"][0]


def read_state(yt, channel_id: str) -> dict:
    videos = read_videos(yt, ALL)
    texts = all(videos.get(v, {}).get("status", {}).get("privacyStatus") == "public" for v in ADD)
    return {
        "order": read_order(yt),
        "videos": videos,
        "playlist": read_playlist(yt),
        "channel": read_channel(yt, channel_id),
        "comment": read_comment(yt) if texts else None,  # 댓글은 문구 단계에서만 필요하다
    }


def read_comment(yt) -> dict | None:
    items = base.list_all(lambda token: yt.commentThreads().list(
        part="snippet", videoId=COMMENT_VIDEO, maxResults=100, pageToken=token))
    hit = [t["snippet"]["topLevelComment"] for t in items if t["snippet"]["topLevelComment"]["id"] == COMMENT_ID]
    return hit[0] if hit else None


def is_due(video: dict) -> bool:
    at = video["status"].get("publishAt")
    return bool(at) and dt.datetime.fromisoformat(at.replace("Z", "+00:00")) <= dt.datetime.now(dt.timezone.utc)


def make_plan(state: dict, channel_id: str) -> dict:
    """쓰기 없이 전부 검사하고 바꿀 값을 만든다. 하나라도 예상과 다르면 여기서 멈춘다."""
    videos, now = state["videos"], state["order"]
    if set(videos) != set(ALL):
        raise SystemExit(f"[오류] 조회되지 않은 영상: {set(ALL) - set(videos)}")
    for ep, vid in enumerate(ALL, 1):
        v = videos[vid]
        if v["snippet"]["channelId"] != channel_id or not v["snippet"]["title"].startswith(f"EP{ep}. "):
            raise SystemExit(f"[오류] 채널 또는 EP 번호가 다릅니다: {vid}")
    if now != ALL[:len(now)] or len(now) < len(FIRST19):
        raise SystemExit(f"[오류] 재생목록 구성이 예상과 다릅니다: {now}")
    public = [videos[v]["status"]["privacyStatus"] == "public" for v in ADD]
    if public == [False, True]:
        raise SystemExit("[오류] EP21 은 공개인데 EP20 이 공개가 아닙니다 — 확인 필요")
    want_order = FIRST19 + [v for v, p in zip(ADD, public) if p]
    if len(now) > len(want_order):
        raise SystemExit("[오류] 공개되지 않은 편이 이미 재생목록에 있습니다")
    plan = {"want_order": want_order, "add": want_order[len(now):], "texts": all(public), "stage": sum(public),
            "videos": {}, "titles": {}, "playlist": None, "channel": None, "locs": None, "comment": None}
    if not plan["texts"]:
        return plan

    for vid in FIRST19:
        v = videos[vid]
        old = v["snippet"]["description"]
        if set(v.get("localizations", {})) - {"ko"}:
            raise SystemExit(f"[오류] 다른 언어 설명이 있습니다: {vid}")
        new, title = new_desc(old, vid), new_title(v["snippet"]["title"], vid)
        ko = v.get("localizations", {}).get("ko") or {"title": title, "description": new}
        if new_desc(ko["description"], vid) != new or new_title(ko["title"], vid) != title:
            raise SystemExit(f"[오류] ko 제목·설명이 본문과 달라 덮어쓰면 지워집니다: {vid}")
        if (new, title) != (old, v["snippet"]["title"]) or (ko["description"], ko["title"]) != (new, title):
            if not v["snippet"].get("defaultAudioLanguage") or not v["snippet"].get("defaultLanguage"):
                raise SystemExit(f"[오류] 언어 값이 비어 고치면 바뀔 수 있습니다: {vid}")
            plan["videos"][vid], plan["titles"][vid] = new, title

    pl = state["playlist"]
    if set(pl.get("localizations", {})) != {"ko"} or not pl["snippet"].get("defaultLanguage"):
        raise SystemExit("[오류] 재생목록 언어 구성이 예상과 다릅니다")
    if pl["snippet"].get("tags"):
        raise SystemExit("[오류] 재생목록에 태그가 있어 고치면 지워질 수 있습니다")

    def renamed(src: dict) -> dict:
        return {"title": swap(src["title"], PL_TITLE_SWAP, "재생목록 제목"),
                "description": swap(src["description"], PL_DESC_SWAP, "재생목록 설명")}
    body = {"snippet": {**renamed(pl["snippet"]), "defaultLanguage": pl["snippet"]["defaultLanguage"]},
            "localizations": {"ko": renamed(pl["localizations"]["ko"])}}
    if any(pl["snippet"][k] != x for k, x in body["snippet"].items()) or pl["localizations"] != body["localizations"]:
        plan["playlist"] = body

    if set(state["channel"]["brandingSettings"]) != {"channel"}:
        raise SystemExit("[오류] 채널 설정에 모르는 칸이 있어 고치면 지워질 수 있습니다")
    ch = copy.deepcopy(state["channel"]["brandingSettings"]["channel"])
    if not ch.get("defaultLanguage"):
        raise SystemExit("[오류] 채널 기본 언어가 비어 있습니다")
    ch["description"] = swap(ch["description"], CHANNEL_SWAP, "채널 소개")
    if len(ch["description"]) > 1000:
        raise SystemExit("[오류] 채널 소개가 1000자를 넘습니다")
    if ch != state["channel"]["brandingSettings"]["channel"]:
        plan["channel"] = ch
    locs = copy.deepcopy(state["channel"].get("localizations") or {})
    if set(locs) != {"en_US"}:
        raise SystemExit(f"[오류] 채널 번역 구성이 예상과 다릅니다: {sorted(locs)}")
    locs["en_US"]["description"] = swap(locs["en_US"]["description"], CHANNEL_SWAP, "채널 번역")
    if locs != state["channel"]["localizations"]:
        plan["locs"] = locs

    if not state["comment"]:
        raise SystemExit("[오류] EP1 댓글을 찾지 못했습니다")
    cs = state["comment"]["snippet"]
    if cs.get("authorChannelId", {}).get("value") != channel_id:
        raise SystemExit("[오류] EP1 댓글이 우리 채널 댓글이 아닙니다")
    text = swap(cs["textOriginal"], COMMENT_SWAP, "EP1 댓글")
    if text.count(COMMENT_DROP) == 1:
        text = text.replace(COMMENT_DROP, "")
    elif "다음 화(EP2)" in text:
        raise SystemExit("[오류] EP1 댓글의 「다음 화」 줄 모양이 예상과 다릅니다")
    if text != cs["textOriginal"]:
        plan["comment"] = text
    return plan


def expected(before: dict, plan: dict) -> dict:
    """반영 뒤 있어야 할 상태 — 계획한 문구 말고는 모두 전과 같아야 한다."""
    e = copy.deepcopy(before)
    e["order"] = plan["want_order"]
    for vid, d in plan["videos"].items():
        e["videos"][vid]["snippet"].update(title=plan["titles"][vid], description=d)
        if "ko" in e["videos"][vid].get("localizations", {}):
            e["videos"][vid]["localizations"]["ko"].update(title=plan["titles"][vid], description=d)
    if plan["playlist"]:
        e["playlist"]["snippet"].update(plan["playlist"]["snippet"])
        e["playlist"]["localizations"] = plan["playlist"]["localizations"]
    if plan["channel"]:
        e["channel"]["brandingSettings"]["channel"] = plan["channel"]
    if plan["locs"]:
        e["channel"]["localizations"] = plan["locs"]
    if plan["comment"]:
        e["comment"]["snippet"]["textOriginal"] = plan["comment"]
    return e


def differences(want: dict, got: dict) -> list[str]:
    bad = [] if want["order"] == got["order"] else ["재생목록 순서"]
    for vid in ALL:
        w, g = want["videos"][vid], got["videos"].get(vid)
        if g is None:
            bad.append(vid)
            continue
        same = all(w["snippet"].get(k) == g["snippet"].get(k) for k in SNIPPET_KEYS)
        # EP21 은 실행 중 예약 시각이 지나 공개될 수 있다
        opened = w["status"]["privacyStatus"] == "private" and is_due(w) and g["status"]["privacyStatus"] == "public"
        keys = (set(w["status"]) | set(g["status"])) - {"uploadStatus"} - ({"privacyStatus", "publishAt"} if opened else set())
        if not same or w.get("localizations") != g.get("localizations") or any(w["status"].get(k) != g["status"].get(k) for k in keys):
            bad.append(vid)
    w, g = want["playlist"], got["playlist"]
    if any(w["snippet"].get(k) != g["snippet"].get(k) for k in ("title", "description", "defaultLanguage", "tags")) \
            or w.get("localizations") != g.get("localizations") or w["status"] != g["status"]:
        bad.append("재생목록 문구")
    if want["channel"]["brandingSettings"] != got["channel"]["brandingSettings"]:
        bad.append("채널 소개")
    if want["channel"].get("localizations") != got["channel"].get("localizations"):
        bad.append("채널 번역")
    text = [c and c["snippet"]["textOriginal"] for c in (want["comment"], got["comment"])]
    if want["comment"] and text[0] != text[1]:
        bad.append("EP1 댓글")
    return bad


def show(before: dict, plan: dict) -> None:
    print("재생목록에 추가:", [before["videos"][v]["snippet"]["title"] for v in plan["add"]])
    if not plan["texts"]:
        print("문구 수정: EP20·21 이 모두 공개된 뒤에 합니다(지금은 건너뜀)")
        return
    after = expected(before, plan)
    pairs = [("재생목록 제목", before["playlist"]["snippet"]["title"], after["playlist"]["snippet"]["title"]),
             ("재생목록 설명", before["playlist"]["snippet"]["description"], after["playlist"]["snippet"]["description"])]
    pairs += [(f"재생목록 ko {k}", before["playlist"]["localizations"]["ko"][k], after["playlist"]["localizations"]["ko"][k]) for k in ("title", "description")]
    pairs += [("EP15 제목", before["videos"][DONE_VIDEO]["snippet"]["title"], after["videos"][DONE_VIDEO]["snippet"]["title"])]
    pairs += [(f"EP{n} 설명", before["videos"][v]["snippet"]["description"], after["videos"][v]["snippet"]["description"]) for n, v in enumerate(FIRST19, 1)]
    pairs += [("채널 소개", before["channel"]["brandingSettings"]["channel"]["description"], after["channel"]["brandingSettings"]["channel"]["description"]),
              ("채널 번역", before["channel"]["localizations"]["en_US"]["description"], after["channel"]["localizations"]["en_US"]["description"]),
              ("EP1 댓글", before["comment"]["snippet"]["textOriginal"], after["comment"]["snippet"]["textOriginal"])]
    for name, old, new in pairs:
        o, n = old.split("\n"), new.split("\n")
        print(f"[{name}]" + (" 고칠 것 없음" if old == new else ""))
        for line in [x for x in o if x not in n]:
            print("  -", line)
        for line in [x for x in n if x not in o]:
            print("  +", line)


def unchanged(same: bool, where: str) -> None:
    if not same:
        raise SystemExit(f"[중단] 읽은 뒤 그 사이에 값이 바뀌었습니다 — 다시 실행: {where}")


def write(yt, before: dict, plan: dict, channel_id: str, wait: float) -> None:
    """하나마다 쓰기 직전에 다시 읽어, 처음 읽은 값과 다르면 덮어쓰지 않고 멈춘다."""
    for vid in plan["add"]:
        at = plan["want_order"].index(vid)
        mark = BACKUP / f"adding_{vid}"
        if mark.exists():
            raise SystemExit(f"[중단] 앞 실행에서 추가 결과를 못 받았습니다. 몇 분 뒤에도 재생목록에 없으면 {mark} 를 지우고 다시 실행")
        unchanged(read_order(yt) == plan["want_order"][:at], "재생목록 순서")
        mark.open("xb").close()  # 동시에 두 번 실행돼도 한쪽만 만든다
        try:
            insert(yt, vid, at)
        except Exception as error:
            # 유튜브가 거절(4xx)을 답한 경우만 지운다 — 응답 끊김·서버 오류(5xx)는 추가됐을 수 있어 표시를 남긴다
            if 400 <= int(getattr(getattr(error, "resp", None), "status", 0)) < 500:
                mark.unlink()
            raise
        for _ in range(8):  # 목록에 실제로 보일 때까지 표시를 남겨, 다시 실행해도 두 번 넣지 않게 한다
            if read_order(yt) == plan["want_order"][:at + 1]:
                break
            time.sleep(wait)
        else:
            raise SystemExit(f"[중단] 추가했지만 목록에 아직 안 보입니다 — 몇 분 뒤 다시 실행: {vid}")
        mark.unlink()
        print("[추가]", vid)
    write_texts(yt, before, plan, channel_id)


def insert(yt, vid: str, at: int) -> None:
    yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": PLAYLIST, "position": at,
        "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()


def write_texts(yt, before: dict, plan: dict, channel_id: str) -> None:
    if plan["playlist"]:
        now = read_playlist(yt)
        unchanged(all(now["snippet"].get(k) == before["playlist"]["snippet"].get(k) for k in ("title", "description", "defaultLanguage", "tags"))
                  and now["localizations"] == before["playlist"]["localizations"], "재생목록 문구")
        yt.playlists().update(part="snippet,localizations", body={"id": PLAYLIST, **plan["playlist"]}).execute()
        print("[재생목록 문구]")
    for vid, d in plan["videos"].items():
        now = read_videos(yt, [vid])[vid]
        unchanged(all(now["snippet"].get(k) == before["videos"][vid]["snippet"].get(k) for k in SNIPPET_KEYS)
                  and now.get("localizations") == before["videos"][vid].get("localizations"), vid)
        yt.videos().update(part="snippet", body={"id": vid, "snippet": {**base.preserved_snippet(before["videos"][vid], d), "title": plan["titles"][vid]}}).execute()
        print("[설명]", vid)
    if plan["channel"]:
        unchanged(read_channel(yt, channel_id)["brandingSettings"] == before["channel"]["brandingSettings"], "채널 소개")
        yt.channels().update(part="brandingSettings", body={"id": channel_id, "brandingSettings": {"channel": plan["channel"]}}).execute()
        print("[채널 소개]")
    if plan["locs"]:
        # 채널 소개를 고치면 번역이 저절로 따라올 수 있어, 이미 목표값인 것도 허용한다
        unchanged(read_channel(yt, channel_id)["localizations"] in (before["channel"]["localizations"], plan["locs"]), "채널 번역")
        yt.channels().update(part="localizations", body={"id": channel_id, "localizations": plan["locs"]}).execute()
        print("[채널 번역]")
    if plan["comment"]:
        now = read_comment(yt)
        unchanged(bool(now) and now["snippet"]["textOriginal"] == before["comment"]["snippet"]["textOriginal"], "EP1 댓글")
        yt.comments().update(part="snippet", body={"id": COMMENT_ID, "snippet": {"textOriginal": plan["comment"]}}).execute()
        print("[EP1 댓글] — 고정이 풀렸는지 Studio 에서 확인 필요")


def main(argv: list[str] | None = None, yt=None, wait: float = 5) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] if argv is None else argv
    if set(args) - {"--apply"}:
        raise SystemExit(f"[오류] 모르는 옵션: {args}")
    yt = yt or base.get_service()
    channel_id = base.assert_channel(yt)
    before = read_state(yt, channel_id)
    plan = make_plan(before, channel_id)
    late = [v for v in ADD if before["videos"][v]["status"]["privacyStatus"] != "public" and is_due(before["videos"][v])]
    if late:
        raise SystemExit(f"[오류] 예약 시각이 지났는데 아직 공개 전입니다 — 몇 분 뒤 다시 실행: {late}")
    show(before, plan)
    if "--apply" not in args:
        print("[미리보기] 쓰기 0")
        return 0
    BACKUP.mkdir(exist_ok=True)
    path = BACKUP / f"before_{plan['stage']}_{dt.datetime.now():%Y%m%d_%H%M%S_%f}.json"
    part = path.with_suffix(".tmp")  # 다 쓴 뒤 이름을 바꿔, 끊겨도 잘린 백업이 기준이 되지 않게 한다
    part.write_bytes(json.dumps(before, ensure_ascii=False, indent=1).encode("utf-8"))
    part.replace(path)
    print("[백업]", path)
    oldest = min(BACKUP.glob(f"before_{plan['stage']}_*.json"))
    first = json.loads(oldest.read_bytes().decode("utf-8"))
    want = expected(first, make_plan(first, channel_id))
    drift = differences(want, expected(before, plan))  # 앞 실행 뒤 다른 값이 바뀌었으면 아무것도 쓰기 전에 멈춘다
    ko = lambda s, v: s["videos"][v].get("localizations", {}).get("ko")
    drift += [f"{v} ko" for v in ALL if ko(before, v) not in (ko(first, v), ko(want, v))]
    if drift:
        raise SystemExit(f"[중단] 첫 백업 뒤 바뀐 값이 있습니다: {drift} — 일부러 고친 것이면 {oldest} 를 다른 폴더로 옮기고 다시 실행")
    write(yt, before, plan, channel_id, wait)
    for turn in range(8):  # 고친 직후엔 옛 값이 읽힐 때가 있다
        if turn:
            time.sleep(wait)
        bad = differences(want, read_state(yt, channel_id))
        if not bad:
            break
    left = "" if plan["texts"] else " (문구 수정은 EP21 공개 뒤에 남아 있음)"
    print("[대조] 전부 일치" + left if not bad else f"[대조] 다름 — 확인 필요: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
