#!/usr/bin/env python3
"""긴 영상 2~8편 자막에서 금액이 쉼표 자리에서 끊기는 것을 고쳐 같은 자막 트랙에 교체(1회용, 2026-12-19).

지금 유튜브 자막을 내려받아 백업하고, 끊긴 금액이 있는 줄만 고친다. 나머지 줄은 글·시각을 그대로 둔다.
고친 뒤의 금액 목록이 대본(audio/<장>/timing.json)의 금액 목록과 같을 때만 바꾼다.
기본은 미리보기, --apply 로 반영. 영상 파일·설명·통계는 건드리지 않는다.
"""
from __future__ import annotations

import json
import re
import sys

import gagyebu_long_upload_1202 as base

VIDEOS = {
    "ep2_항목별합계": "INL-rJQ1XCg", "ep3_다음달로잇기": "2QiAd4LnI1U", "ep4_통장맞추기": "aSBZnsqNpGE",
    "ep5_통장카드별합계": "YlY7afjwmLs", "ep6_할부자동계산": "Qzm0xWwU9Kc", "ep7_이월과검산": "DoMfCJR3rqc",
    "ep8_연간요약과서식": "rhWhbQ432T0",
}
BACKUP = base.HERE / "backup_captions_1219"
OUT = BACKUP / "new"


def cues(text: str) -> list[tuple[float, float, str]]:
    out = []
    for block in re.split(r"\n\s*\n", text.lstrip("\ufeff").replace("\r\n", "\n").strip()):
        rows = block.split("\n")
        t = [int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
             for h, m, s, ms in re.findall(r"(\d+):(\d+):(\d+)[,.](\d+)", rows[1])]
        out.append((t[0], t[1], " ".join(rows[2:])))
    return out


def flat(items) -> str:
    return re.sub(r"\s", "", "".join(c[2] for c in items))


def broken(items) -> int:
    x = [c[2] for c in items]
    return sum(bool(re.search(r"\d,$", a) and re.match(r"\d{3}", b)) for a, b in zip(x, x[1:])) + sum(
        len(re.findall(r"\d, \d{3}", a)) for a in x)


def fix(items) -> list[tuple[float, float, str]]:
    """줄 안의 「1, 005, 000원」은 붙이고, 줄 사이에서 끊긴 금액은 앞 조각을 다음 줄로 옮긴다(경계 시각은 글자 수만큼 당김)."""
    cs = [[a, b, re.sub(r"(?<=\d), (?=\d{3}(?!\d))", ",", t)] for a, b, t in items]
    i = 0
    while i + 1 < len(cs):
        a, b = cs[i], cs[i + 1]
        if re.search(r"\d,$", a[2]) and re.match(r"\d{3}(?!\d)", b[2]):
            head, _, tail = a[2].rpartition(" ")
            b[2] = tail + b[2]
            if head:
                cut = a[0] + (a[1] - a[0]) * len(head) / len(a[2])
                if abs(a[1] - b[0]) < 0.05:
                    a[1] = b[0] = cut
                a[2] = head
            else:
                b[0] = a[0]
                del cs[i]
                i = max(i - 1, 0)
                continue
        i += 1
    return [tuple(c) for c in cs]


def stamp(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def amounts(text: str) -> list[str]:
    return sorted(re.findall(r"\d{1,3}(?:,\d{3})+(?!\d)", text))


def script_text(folder: str) -> str:
    files = sorted((base.BASE / folder / "audio").glob("sc*/timing.json"))
    return "\n".join(line["text"] for f in files for line in json.loads(f.read_text(encoding="utf-8"))["lines"])


def track(yt, vid: str) -> dict:
    found = [c for c in yt.captions().list(part="snippet", videoId=vid).execute()["items"]
             if c["snippet"]["language"] == "ko" and c["snippet"]["trackKind"] == "standard"]
    if len(found) != 1:
        raise SystemExit(f"[오류] {vid} 한국어 자막 트랙이 {len(found)}개")
    return found[0]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from googleapiclient.http import MediaFileUpload
    apply = "--apply" in sys.argv[1:]
    yt = base.get_service()
    channel = base.assert_channel(yt)
    OUT.mkdir(parents=True, exist_ok=True)
    owners = {v["id"]: v["snippet"] for v in yt.videos().list(part="snippet", id=",".join(VIDEOS.values())).execute()["items"]}
    plan = []
    for folder, vid in VIDEOS.items():
        n = folder[2]
        if owners[vid]["channelId"] != channel or f"{n}편" not in owners[vid]["title"]:
            raise SystemExit(f"[오류] 채널·편 번호 불일치: {folder} {vid}")
        cap = track(yt, vid)
        old_file = BACKUP / f"{vid}_{cap['snippet']['lastUpdated'][:19].replace(':', '')}.srt"
        if not old_file.is_file():
            old_file.write_bytes(yt.captions().download(id=cap["id"], tfmt="srt").execute())
        new_file = OUT / f"{folder}.srt"
        old = cues(old_file.read_text(encoding="utf-8-sig"))
        new = fix(old)
        new_file.write_bytes(("\ufeff" + "\n".join(
            f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for i, (a, b, t) in enumerate(new, 1))).encode("utf-8"))
        assert [(round(a, 3), round(b, 3), t) for a, b, t in new] == cues(new_file.read_text(encoding="utf-8-sig"))
        same_amounts = amounts("\n".join(c[2] for c in new)) == amounts(script_text(folder))
        times = all(a < b for a, b, _ in new) and all(x[0] <= y[0] for x, y in zip(new, new[1:]))
        ok = flat(old) == flat(new) and same_amounts and times and broken(new) == 0
        changed = len(set(new) - set(old))
        print(f"{n}편 {vid} {'OK' if ok else '다름!'} · 줄 {len(old)}→{len(new)} · 금액 깨짐 {broken(old)}→{broken(new)}"
              f" · 손댄 줄 {changed} · 금액 대본과 {'같음' if same_amounts else '다름'} · 시각 순서 {times} · 가장 긴 줄 {max(len(c[2]) for c in new)}자")
        if not ok:
            raise SystemExit("[중단] 올라가 있는 자막과 내용이 달라 바꾸지 않습니다")
        if broken(old):
            plan.append((n, vid, cap["id"], new_file))
    if not apply:
        print(f"[미리보기] 바꿀 자막 {len(plan)}개, 쓰기 0")
        return 0
    for n, vid, cap_id, new_file in plan:
        yt.captions().update(part="snippet", body={"id": cap_id, "snippet": {"isDraft": False}},
                             media_body=MediaFileUpload(str(new_file), mimetype="application/octet-stream")).execute()
        print(f"[반영] {n}편 {vid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
