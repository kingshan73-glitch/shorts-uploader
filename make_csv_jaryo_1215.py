"""「자료 가져가」 해냄이 챌린지 쇼츠 업로드 CSV — 해냄이, 비공개."""
import csv, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
title = "자료 가져가~ 해냄이 챌린지 | 해냄에듀 선생님 자료실 #Shorts"
desc = """하나, 둘, 셋, 넷! 자료 가져가~
해냄에듀 해냄이가 가방에서 수업 자료를 꺼내 왔어요. 선생님, 수업 PPT도 활동지도 평가 자료도 가져가세요!

■ 해냄에듀 선생님 자료실
▶ 교과서별 수업 PPT, 활동지, 평가 자료 등
▶ 바로 가기: https://www.hnedu.co.kr/teacher/teacher.php
※ 교과서마다 올라와 있는 자료가 다릅니다. 내려받으려면 로그인과 교사 인증이 필요합니다.

이 영상은 AI 영상 도구로 만들었습니다.

#해냄에듀 #해냄이 #자료가져가 #해냄이챌린지 #선생님자료실"""
tags = "해냄에듀;해냄이;자료가져가;해냄이챌린지;선생님자료실;수업자료;수업PPT;활동지;평가자료;shorts"
assert len(title) <= 100 and "<" not in desc and ">" not in desc
out = Path(__file__).with_name("videos_jaryo_1215.csv"); assert not out.exists()
with open(out, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["file", "title", "description", "tags", "publish_at", "status", "video_id", "url"])
    w.writerow([sys.argv[1], title, desc, tags, "", "", "", ""])
print(out)
