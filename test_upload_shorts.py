import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import httplib2
from googleapiclient.errors import HttpError
from googleapiclient.http import HttpRequest

import upload_shorts as uploader


def http_error(status, not_uploaded=False):
    error = HttpError(httplib2.Response({"status": str(status)}), b"{}")
    error.not_uploaded = not_uploaded
    return error


class BatchFixture(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.csv = self.root / "한글.목록.csv"
        self.journal = self.root / "한글.목록.uploads.jsonl"
        self.first = "첫 영상.mp4"
        self.second = "둘.mp4"
        for name in (self.first, self.second):
            (self.root / name).write_bytes(name.encode())
        self.rows(self.first)
        self.service = self.start_patch("get_service")
        self.upload = self.start_patch("upload_one", return_value="가짜ID")
        self.sleep = self.start_patch("time.sleep")

    def start_patch(self, name, **kwargs):
        patcher = patch(f"upload_shorts.{name}", **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def rows(self, *names):
        uploader.write_csv(self.csv, [
            dict(file=name, title="합성 제목") if isinstance(name, str) else name
            for name in names
        ])

    def key(self, name):
        return name, hashlib.sha256((self.root / name).read_bytes()).hexdigest()

    def record(self, event, name=None, vid=None):
        uploader.append_event(self.journal, self.key(name or self.first), event, vid)

    def records(self):
        return [json.loads(line) for line in self.journal.read_text(encoding="utf-8").splitlines()]

    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["upload_shorts.py", "--csv", str(self.csv), "--dir", str(self.root), *args]
        with patch.object(sys, "argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as exited:
                uploader.main()
        return exited.exception.code, stdout.getvalue() + stderr.getvalue()


class UploadBatchTest(BatchFixture):
    def test_events_are_synced_before_upload_and_csv(self):
        real_sync = os.fsync
        real_write = uploader.write_csv

        def upload(*args):
            self.assertEqual(sync.call_count, 1)
            self.assertEqual(self.records()[0]["event"], "started")
            return "가짜ID"

        def save(path, rows):
            self.assertEqual(sync.call_count, 2)
            self.assertEqual(self.records()[-1]["event"], "uploaded")
            self.assertEqual(uploader.read_csv(path)[0]["status"], "")
            real_write(path, rows)

        self.upload.side_effect = upload
        with patch.object(uploader.os, "fsync", wraps=real_sync) as sync:
            with patch.object(uploader, "write_csv", side_effect=save):
                self.assertEqual(self.invoke()[0], 0)
        started, uploaded = self.records()
        for record, vid in ((started, None), (uploaded, "가짜ID")):
            self.assertEqual(set(record), {"event", "file", "sha256", "video_id", "at"})
            self.assertEqual((record["file"], record["sha256"]), self.key(self.first))
            self.assertEqual(record["video_id"], vid)
            self.assertIsNotNone(uploader.datetime.fromisoformat(record["at"]).tzinfo)
        self.assertEqual(uploader.read_csv(self.csv)[0]["video_id"], "가짜ID")

    def test_started_write_failure_prevents_upload(self):
        with patch.object(uploader.os, "fsync", side_effect=OSError("합성 오류")):
            code, output = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn("시작 기록 저장 실패", output)
        self.upload.assert_not_called()

    def test_uploaded_write_failure_saves_csv_and_stops_batch(self):
        self.rows(self.first, self.second)
        append = uploader.append_event

        def save(path, key, event, video_id=None):
            if event == "uploaded":
                raise OSError("합성 오류")
            append(path, key, event, video_id)

        with patch.object(uploader, "append_event", side_effect=save):
            code, output = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn("!!!", output)
        self.assertIn("가짜ID | URL https://youtu.be/가짜ID", output)
        self.assertIn("가짜ID", output.split("== 결과 요약 ==")[1])
        self.upload.assert_called_once()
        self.assertEqual([row["status"] for row in uploader.read_csv(self.csv)], ["uploaded", ""])
        self.assertEqual([record["event"] for record in self.records()], ["started"])

    def test_csv_save_failure_reports_id_and_recovers_on_rerun(self):
        original = self.csv.read_bytes()
        with patch.object(uploader.os, "replace", side_effect=PermissionError("합성 오류")) as replace:
            code, output = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn("업로드는 됐음, 다시 실행하면 기록에서 CSV 를 채움", output)
        self.assertIn("https://youtu.be/가짜ID", output.split("== 결과 요약 ==")[1])
        self.assertEqual(replace.call_count, uploader.MAX_RETRIES + 1)
        self.assertEqual(self.csv.read_bytes(), original)
        self.assertCountEqual(self.root.iterdir(), [
            self.csv, self.journal, self.root / self.first, self.root / self.second])
        self.assertEqual(self.invoke()[0], 0)
        self.upload.assert_called_once()
        row = uploader.read_csv(self.csv)[0]
        self.assertEqual((row["status"], row["video_id"], row["url"]),
                         ("uploaded", "가짜ID", "https://youtu.be/가짜ID"))

    def test_csv_permission_retry_replaces_from_same_directory(self):
        replace = os.replace
        seen = []

        def replace_once(source, target):
            seen.append(Path(source))
            self.assertEqual(Path(source).parent, self.root)
            if len(seen) == 1:
                raise PermissionError
            replace(source, target)

        with patch.object(uploader.os, "replace", side_effect=replace_once):
            self.rows(self.second)
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0], seen[1])
        self.assertFalse(seen[0].exists())
        self.sleep.assert_called_once()
        self.assertEqual(uploader.read_csv(self.csv)[0]["file"], self.second)

    def test_csv_serialization_failure_preserves_original(self):
        original = self.csv.read_bytes()
        paths = set(self.root.iterdir())
        with patch.object(uploader.csv.DictWriter, "writerows", side_effect=OSError):
            with self.assertRaises(OSError):
                self.rows(self.second)
        self.assertEqual(self.csv.read_bytes(), original)
        self.assertEqual(set(self.root.iterdir()), paths)

    def test_journal_checks_continue_after_upload_limit(self):
        third = "셋.mp4"
        (self.root / third).write_bytes(b"third")
        self.rows(self.first, self.second, third)
        self.record("started", self.second)
        self.record("uploaded", self.second, "복구ID")
        self.record("started", third)
        code, output = self.invoke("--limit", "1")
        self.assertEqual(code, 1)
        self.assertIn("스튜디오", output)
        self.assertIn('--force-reupload "셋.mp4"', output)
        self.upload.assert_called_once()
        self.assertEqual([row["video_id"] for row in uploader.read_csv(self.csv)],
                         ["가짜ID", "복구ID", ""])

    def test_recovery_before_limit_leaves_upload_slot(self):
        self.rows(self.first, self.second)
        self.record("uploaded", self.first, "복구ID")
        self.assertEqual(self.invoke("--limit", "1")[0], 0)
        self.assertEqual(self.upload.call_args.args[1], str(self.root / self.second))

    def test_force_only_named_files_and_respects_csv_status(self):
        third, fourth = "셋.mp4", "넷.mp4"
        for name in (third, fourth):
            (self.root / name).write_bytes(name.encode())
        self.rows(self.first, self.first, self.second, third,
                  dict(file=fourth, status="uploaded", video_id="기존ID"))
        self.record("started", self.first)
        self.record("started", self.second)
        self.record("started", third)
        code, output = self.invoke("--force-reupload", self.first, "--force-reupload", self.second,
                                   "--force-reupload", fourth)
        self.assertEqual(code, 1)
        self.assertIn("결과 불명", output)
        self.assertEqual([call.args[1] for call in self.upload.call_args_list],
                         [str(self.root / self.first), str(self.root / self.second)])
        self.assertEqual(uploader.read_csv(self.csv)[-1]["video_id"], "기존ID")

    def test_repeating_force_command_recovers_instead_of_uploading(self):
        self.record("started")
        with patch.object(uploader.os, "replace", side_effect=PermissionError):
            self.assertEqual(self.invoke("--force-reupload", self.first)[0], 1)
        self.assertEqual(self.invoke("--force-reupload", self.first)[0], 0)
        self.upload.assert_called_once()
        self.assertEqual(uploader.read_csv(self.csv)[0]["video_id"], "가짜ID")

    def test_unknown_force_name_stops_before_upload(self):
        code, output = self.invoke("--force-reupload", "오타.mp4")
        self.assertEqual(code, 1)
        self.assertIn("오타.mp4", output)
        self.upload.assert_not_called()

    def test_renamed_file_uses_the_same_record(self):
        self.record("uploaded", vid="이전ID")
        (self.root / self.first).rename(self.root / "새 이름.mp4")
        self.rows("새 이름.mp4")
        self.assertEqual(self.invoke()[0], 0)
        self.upload.assert_not_called()
        self.assertEqual(uploader.read_csv(self.csv)[0]["video_id"], "이전ID")

    def test_later_records_do_not_hide_success(self):
        self.record("uploaded", vid="이전ID")
        self.record("started")
        self.record("failed")
        self.assertEqual(self.invoke()[0], 0)
        self.upload.assert_not_called()
        self.assertEqual(uploader.read_csv(self.csv)[0]["video_id"], "이전ID")

    def test_offline_before_session_is_failed_and_stops_batch(self):
        self.rows(self.first, self.second)
        error = OSError()
        error.not_uploaded = True
        self.upload.side_effect = error
        self.assertEqual(self.invoke()[0], 1)
        self.upload.assert_called_once()
        self.assertEqual([record["event"] for record in self.records()], ["started", "failed"])

    def test_changed_content_has_a_different_record_key(self):
        self.record("uploaded", vid="이전ID")
        (self.root / self.first).write_bytes(b"changed")
        self.assertEqual(self.invoke()[0], 0)
        self.upload.assert_called_once()
        self.assertEqual(self.records()[-1]["sha256"], self.key(self.first)[1])

    def test_corrupt_journal_stops_before_auth_with_line_number(self):
        self.record("started")
        first_line = self.journal.read_bytes()
        for broken in (b"{\n", b"\xff\n", b"{}\n", first_line.rstrip(b"\n")):
            with self.subTest(broken=broken):
                self.journal.write_bytes(first_line + broken)
                code, output = self.invoke()
                self.assertEqual(code, 1)
                self.assertIn("2번째 줄", output)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_definite_failure_can_retry(self):
        self.upload.side_effect = [http_error(403, True), "가짜ID"]
        self.assertEqual(self.invoke()[0], 1)
        self.assertEqual([record["event"] for record in self.records()], ["started", "failed"])
        self.assertEqual(self.invoke()[0], 0)
        self.assertEqual(self.upload.call_count, 2)

    def test_uncertain_failures_keep_started_and_block_rerun(self):
        for error in (http_error(403), http_error(404), http_error(410), http_error(503), OSError(),
                      httplib2.HttpLib2Error(), RuntimeError(), KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__, status=getattr(error, "status_code", None)):
                self.journal.write_bytes(b"")
                self.upload.reset_mock()
                self.upload.side_effect = error
                self.assertEqual(self.invoke()[0], 1)
                self.assertEqual([record["event"] for record in self.records()], ["started"])
                self.assertEqual(self.invoke()[0], 1)
                self.upload.assert_called_once()

    def test_dry_run_does_not_create_or_change_files(self):
        def snapshot():
            return {path.name: path.read_bytes() for path in self.root.iterdir()}

        before = snapshot()
        self.assertEqual(self.invoke("--dry-run")[0], 0)
        self.assertEqual(snapshot(), before)
        self.rows(self.first, self.second)
        self.record("uploaded", self.first, "복구ID")
        self.record("started", self.second)
        before = snapshot()
        code, output = self.invoke("--dry-run")
        self.assertEqual(code, 1)
        self.assertIn("CSV 복구 예정", output)
        self.assertIn("업로드 결과 불명", output)
        self.assertEqual(snapshot(), before)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_locked_journal_prevents_second_batch(self):
        with uploader.journal_lock(self.journal):
            code, output = self.invoke()
        self.assertEqual(code, 1)
        self.assertIn("실행 중", output)
        self.service.assert_not_called()
        self.upload.assert_not_called()
        self.assertEqual(self.invoke()[0], 0)


class CrossCsvTest(BatchFixture):
    def other(self, event, vid=None, *, journal="다른.uploads.jsonl", name=None):
        path = self.root / journal
        uploader.append_event(path, (name or "원래 파일명.mp4", self.key(self.first)[1]), event, vid)
        return path

    def test_other_uploaded_blocks_without_changing_csv(self):
        path = self.other("uploaded", "다른ID")
        before = self.csv.read_bytes(), path.read_bytes()
        code, output = self.invoke()
        self.assertEqual(code, 1, output)
        for value in (path.name, "다른ID", "https://youtu.be/다른ID", "실패 1건"):
            self.assertIn(value, output)
        self.assertEqual((self.csv.read_bytes(), path.read_bytes()), before)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_other_started_blocks(self):
        path = self.other("started")
        code, output = self.invoke()
        self.assertEqual(code, 1, output)
        self.assertIn(path.name, output)
        self.assertIn("결과 불명", output)
        self.upload.assert_not_called()

    def test_other_failed_allows_upload(self):
        path = self.other("started")
        self.other("failed")
        before = path.read_bytes()
        self.assertEqual(self.invoke()[0], 0)
        self.upload.assert_called_once()
        self.assertEqual(path.read_bytes(), before)

    def test_other_records_prefer_uploaded_then_started(self):
        failed = self.other("failed", journal="a.uploads.jsonl")
        started = self.other("started", journal="b.uploads.jsonl")
        code, output = self.invoke()
        self.assertEqual(code, 1, output)
        self.assertIn(started.name, output)
        self.assertNotIn(failed.name, output)
        uploaded = self.other("uploaded", "다른ID", journal="c.uploads.jsonl")
        code, output = self.invoke()
        self.assertEqual(code, 1, output)
        self.assertIn(uploaded.name, output)
        self.assertNotIn(started.name, output)
        self.upload.assert_not_called()

    def test_allow_duplicate_only_named_files(self):
        third = "셋.mp4"
        (self.root / third).write_bytes(b"third")
        self.rows(self.first, self.second, third)
        other = self.other("uploaded", "다른ID")
        uploader.append_event(other, self.key(self.second), "started")
        uploader.append_event(other, self.key(third), "started")
        code, output = self.invoke("--allow-duplicate", self.first, "--allow-duplicate", self.second)
        self.assertEqual(code, 1, output)
        self.assertEqual([call.args[1] for call in self.upload.call_args_list],
                         [str(self.root / self.first), str(self.root / self.second)])

    def test_allow_duplicate_respects_own_started_and_uploaded(self):
        self.other("uploaded", "다른ID")
        self.record("started")
        code, output = self.invoke("--allow-duplicate", self.first)
        self.assertEqual(code, 1, output)
        self.assertIn("--force-reupload", output)
        self.record("uploaded", vid="내ID")
        self.assertEqual(self.invoke("--allow-duplicate", self.first)[0], 0)
        self.assertEqual(uploader.read_csv(self.csv)[0]["video_id"], "내ID")
        self.upload.assert_not_called()

    def test_force_reupload_cannot_override_other_uploaded(self):
        self.record("started")
        path = self.other("uploaded", "다른ID")
        code, output = self.invoke("--force-reupload", self.first)
        self.assertEqual(code, 1, output)
        self.assertIn(path.name, output)
        self.upload.assert_not_called()

    def test_unknown_allow_duplicate_stops_before_upload(self):
        code, output = self.invoke("--allow-duplicate", "오타.mp4")
        self.assertEqual(code, 1, output)
        self.assertIn("--allow-duplicate 파일이 CSV 에 없습니다", output)
        self.assertIn("오타.mp4", output)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_corrupt_other_journal_stops_even_with_override(self):
        path = self.root / "깨진.uploads.jsonl"
        path.write_bytes(b"{\n")
        for args in ((), ("--dry-run",)):
            code, output = self.invoke("--allow-duplicate", self.first, *args)
            self.assertEqual(code, 1, output)
            self.assertIn(path.name, output)
            self.assertIn("1번째 줄", output)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_cross_csv_dry_run_does_not_create_or_change_files(self):
        path = self.other("uploaded", "다른ID")

        def snapshot():
            return {path.name: path.read_bytes() for path in self.root.iterdir()}

        before = snapshot()
        code, output = self.invoke("--dry-run")
        self.assertEqual(code, 1, output)
        self.assertIn(path.name, output)
        self.assertEqual(snapshot(), before)
        code, output = self.invoke("--dry-run", "--allow-duplicate", self.first)
        self.assertEqual(code, 0, output)
        self.assertIn("업로드 예정", output)
        self.assertEqual(snapshot(), before)
        self.service.assert_not_called()
        self.upload.assert_not_called()

    def test_other_journal_created_before_upload_is_checked_again(self):
        def authenticate(*args):
            self.other("started")
            return Mock()

        self.service.side_effect = authenticate
        code, output = self.invoke()
        self.assertEqual(code, 1, output)
        self.assertIn("다른.uploads.jsonl", output)
        self.assertEqual(self.records(), [])
        self.upload.assert_not_called()

    def test_busy_folder_lock_prevents_upload(self):
        lock = self.root / "all.uploads.lock"
        with ExitStack() as locks, patch.object(uploader, "FOLDER_LOCK_TIMEOUT", 0.01):
            def authenticate(*args):
                locks.enter_context(uploader.journal_lock(lock, temporary=True))
                return Mock()

            self.service.side_effect = authenticate
            code, output = self.invoke()
        self.assertEqual(code, 1, output)
        self.assertIn(lock.name, output)
        self.assertFalse(lock.exists())
        self.assertEqual(self.records(), [])
        self.upload.assert_not_called()

    def test_result_record_waits_longer_than_folder_lock_timeout(self):
        lock = self.root / "all.uploads.lock"
        with ExitStack() as locks, patch.object(uploader, "FOLDER_LOCK_TIMEOUT", 0):
            def upload(youtube, path, body):
                locks.enter_context(uploader.journal_lock(lock, temporary=True))
                return "가짜ID"

            self.upload.side_effect = upload
            self.sleep.side_effect = lambda seconds: locks.close()
            code, output = self.invoke()
        self.assertEqual(code, 0, output)
        self.assertEqual([r["event"] for r in self.records()], ["started", "uploaded"])

    def test_folder_lock_is_released_during_upload(self):
        same_csv = self.root / "같은 영상.csv"
        other_csv = self.root / "다른 영상.csv"
        uploader.write_csv(same_csv, [dict(file=self.first, title="합성 제목")])
        uploader.write_csv(other_csv, [dict(file=self.second, title="합성 제목")])

        def upload(youtube, path, body):
            if path == str(self.root / self.first):
                self.assertEqual(self.records()[0]["event"], "started")
                code, output = self.invoke("--csv", str(same_csv))
                self.assertEqual(code, 1, output)
                self.assertIn(self.journal.name, output)
                self.assertIn("결과 불명", output)
                code, output = self.invoke("--csv", str(other_csv))
                self.assertEqual(code, 0, output)
            return "가짜ID"

        self.upload.side_effect = upload
        with patch.object(uploader, "FOLDER_LOCK_TIMEOUT", 0.01):
            code, output = self.invoke()
        self.assertEqual(code, 0, output)
        self.assertEqual([call.args[1] for call in self.upload.call_args_list],
                         [str(self.root / self.first), str(self.root / self.second)])


class UploadRequestTest(unittest.TestCase):
    def setUp(self):
        self.youtube = Mock()
        self.insert = self.youtube.videos.return_value.insert
        self.req = self.insert.return_value
        self.req.resumable_uri = "합성 세션"

    def send(self, effects):
        self.req.next_chunk.side_effect = effects
        with (patch("googleapiclient.http.MediaFileUpload") as media,
              patch.object(uploader.time, "sleep"), redirect_stdout(io.StringIO())):
            try:
                return uploader.upload_one(self.youtube, "합성.mp4", {})
            finally:
                media.assert_called_once_with("합성.mp4", chunksize=uploader.CHUNK_SIZE, resumable=True)
                self.insert.assert_called_once_with(part="snippet,status", body={}, media_body=media.return_value)

    def test_same_request_and_reset_after_successful_chunk(self):
        errors = [http_error(503), OSError(), httplib2.HttpLib2Error()]
        streak = [errors[i % len(errors)] for i in range(uploader.MAX_RETRIES)]

        def acknowledged():
            self.assertIs(self.req._in_error_state, True)
            return None, None

        effects = [*streak, (None, None), *streak, (None, {"id": "가짜ID"})]
        iterator = iter(effects)

        def next_chunk():
            effect = next(iterator)
            if isinstance(effect, Exception):
                raise effect
            if effect == (None, None):
                return acknowledged()
            return effect

        self.assertEqual(self.send(next_chunk), "가짜ID")
        self.assertEqual(self.req.next_chunk.call_count, len(effects))

    def test_retry_exhaustion_and_non_retryable_errors(self):
        for error, retries in ((http_error(500), uploader.MAX_RETRIES),
                               (OSError(), uploader.MAX_RETRIES), (http_error(404), 0)):
            with self.subTest(error=type(error).__name__, retries=retries):
                self.insert.reset_mock()
                with self.assertRaises(type(error)):
                    self.send([error] * (retries + 1))
                self.assertEqual(self.req.next_chunk.call_count, retries + 1)

    def test_only_impossible_uploads_are_marked_not_uploaded(self):
        lost = OSError()
        for session, effects, expected in (
                ("세션", [http_error(403)], True),
                ("세션", [http_error(404)], False),
                ("세션", [http_error(302)], False),
                ("세션", [lost, http_error(403)], False),
                ("세션", [http_error(503), http_error(401)], False),
                ("세션", [lost] * (uploader.MAX_RETRIES + 1), False),
                (None, [http_error(403)], True),
                (None, [lost] * (uploader.MAX_RETRIES + 1), True)):
            with self.subTest(session=session, effects=effects):
                self.insert.reset_mock()
                self.req.resumable_uri = session
                with self.assertRaises((OSError, HttpError)) as raised:
                    self.send(effects)
                self.assertIs(raised.exception.not_uploaded, expected)

    def test_library_probes_same_session_after_lost_response(self):
        http = Mock()
        session = "https://example.invalid/session"
        http.request.side_effect = [
            (httplib2.Response({"status": "200", "location": session}), b""),
            (httplib2.Response({"status": "503"}), b"{}"),
            OSError("합성 연결 끊김"),
            (httplib2.Response({"status": "200"}), b'{"id":"fake-id"}'),
        ]

        def insert(*, part, body, media_body):
            return HttpRequest(http, lambda response, content: json.loads(content),
                               "https://example.invalid/insert", method="POST",
                               body=json.dumps(body), resumable=media_body)

        self.insert.side_effect = insert
        content = b"synthetic video"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "합성.mp4"
            path.write_bytes(content)
            try:
                with patch.object(uploader.time, "sleep"), redirect_stdout(io.StringIO()):
                    self.assertEqual(uploader.upload_one(self.youtube, str(path), {}), "fake-id")
            finally:
                if self.insert.called:
                    self.insert.call_args.kwargs["media_body"].stream().close()
        self.insert.assert_called_once()
        initial, chunk, first_probe, second_probe = http.request.call_args_list
        self.assertEqual(initial.args[1], "POST")
        for request in (chunk, first_probe, second_probe):
            self.assertEqual(request.args[0], session)
            method = request.args[1] if len(request.args) > 1 else request.kwargs["method"]
            self.assertEqual(method, "PUT")
        for probe in (first_probe, second_probe):
            self.assertEqual(probe.kwargs["headers"]["Content-Range"], f"bytes */{len(content)}")


if __name__ == "__main__":
    unittest.main()
