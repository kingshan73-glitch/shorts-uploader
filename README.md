# Shorts Batch Uploader

로컬 폴더의 세로형 짧은 영상(mp4)을 CSV 메타데이터로 **본인 채널**에 일괄 업로드하는 개인용 CLI.
YouTube Data API v3 사용, 요청 범위는 `youtube.upload` 하나.

- 홈페이지 / 개인정보처리방침 / 약관: https://kingshan73-glitch.github.io/shorts-uploader/ (`docs/`)

## 설치

```
pip install -r requirements.txt
```

## 준비

1. Google Cloud 콘솔에서 YouTube Data API v3 를 켜고, OAuth 클라이언트(데스크톱 앱)를 만든 뒤
   `client_secret.json` 을 내려받아 **스크립트 옆에** 둔다.
2. `videos.sample.csv` 를 복사해 `videos.csv` 를 만들고 채운다.
   - `file` 파일명 (`--dir` 폴더 기준, 기본 `./videos`)
   - `title` (100자 이내), `description`, `tags` (세미콜론 `;` 구분)
   - `publish_at` 예약 공개 시각, ISO-8601 (`2026-09-10T09:00:00+09:00`). 지정하면 `--privacy private` 이어야 한다.
   - `status`, `video_id`, `url` 은 비워 둔다. 성공하면 스크립트가 `uploaded` 와 ID, URL 을 채우며, 이미 `uploaded` 인 행은 건너뛴다.
3. 영상을 `videos/` 폴더에 넣는다.

## 실행

```
python upload_shorts.py --dry-run          # CSV 검증만, 인증/네트워크 없음
python upload_shorts.py                    # 실제 업로드 (첫 실행 시 브라우저 로그인, token.json 저장)
python upload_shorts.py --privacy unlisted --limit 3
```

옵션: `--csv`, `--dir`, `--privacy private|unlisted|public`, `--client-secret`, `--token`, `--limit N`, `--dry-run`

## 예약 시각 관리 (`manage_schedule.py`)

업로드 뒤 예약 공개 시각을 **조회하거나 일괄 변경**한다. 업로더와 스코프가 달라
(`youtube`) 토큰을 `token_manage.json` 에 따로 둔다. `token.json` 은 건드리지 않는다.

```
python manage_schedule.py --list                    # 예약 목록과 현재 쓰이는 시각
python manage_schedule.py --set-time 18:00          # 미리보기
python manage_schedule.py --set-time 18:00 --apply  # 실제 변경
```

- `--set-time` 은 **시:분만** 바꾼다. 각 영상의 예약 날짜는 그대로 둔다.
- 첫 실행 때 인증 URL 이 콘솔에 찍힌다. 브라우저를 자동으로 열지 않는 이유는,
  자동으로 열면 스크립트를 띄운 쪽에서 제어할 수 없는 창이 떠 인증이 멈춘 채로 대기하기 때문이다.

## 업로드 확인 (`verify_upload.py`)

```
python verify_upload.py <video_id> --csv videos.csv
python verify_upload.py <video_id> --csv videos.csv --apply --ai no [--public]
```

기본 실행은 제목·설명·태그를 대조하고 영상 상태를 조회한다. 상태를 변경할 때는
`--apply`와 `--ai yes|no`를 함께 지정한다. `--public`을 추가하면 공개로 바꾼다.
메타데이터가 다르거나, 처리에 실패했거나, 영상이 예약되어 있으면 변경을 중단한다.
유튜브가 합성 여부를 돌려주지 않으면 종료 코드가 0 이어도 안내가 나온다 — 스튜디오 화면에서 확인한다.
관리용 토큰은 기본 `token_manage.json`이며 `--token`으로 다른 파일을 지정할 수 있다.

## 주의

- Google Cloud 프로젝트가 **YouTube API 감사(compliance audit)를 통과하기 전**에는 이 API 로 올린 영상이
  **비공개(private)로 잠깁니다.** 통과 후에는 `--privacy` 로 공개 설정을 바꿀 수 있습니다.
- 인증 정보는 PC 의 `token.json` 에만 저장됩니다. 권한 철회는 https://security.google.com/settings/security/permissions 에서,
  파일 삭제로도 완전히 제거됩니다.
- `client_secret*.json`, `token.json`, `videos/`, `*.mp4` 는 `.gitignore` 로 제외돼 있습니다.
