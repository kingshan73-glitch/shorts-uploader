"""개인 채널(kingshan73) 관리용 토큰 발급 — 재생목록·댓글(youtube.force-ssl) + 통계 읽기(yt-analytics.readonly).

업로드 토큰(token_kingshan73.json)과 회사 채널 토큰(token.json·token_manage.json)은 건드리지 않는다.
브라우저를 자동으로 열지 않고 인증 URL 을 출력한다. 반드시 kingshan73 계정으로 로그인할 것.
사용: python auth_manage_kingshan73.py   → token_kingshan73_manage.json
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
TOKEN = "token_kingshan73_manage.json"


def main() -> int:
    flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
    creds = flow.run_local_server(
        port=8766,
        open_browser=False,
        authorization_prompt_message="[인증 URL] {url}",
        success_message="인증 완료. 이 창은 닫아도 됩니다.",
    )
    with open(TOKEN, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    print(f"[완료] 토큰 저장: {TOKEN}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
