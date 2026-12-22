import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock

from verify_upload import main


class VerifyUploadTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "영상.csv"
        self.row = dict(file="영상.mp4", title="제목", description=" 첫 줄\r\n둘째 줄 ",
                        tags="나;가", publish_at="", status="uploaded", video_id="vid", url="")
        self.write_csv(dict(self.row, video_id="other"), self.row)
        self.service = Mock()
        self.videos = self.service.videos.return_value
        self.read = self.videos.list.return_value.execute
        self.status = dict(privacyStatus="unlisted", selfDeclaredMadeForKids=True,
                           madeForKids=True, embeddable=False, license="creativeCommon",
                           publicStatsViewable=False)
        self.read.return_value = self.response(self.status)

    def write_csv(self, *rows):
        with self.path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.row)
            writer.writeheader()
            writer.writerows(rows)

    def response(self, status):
        return {"items": [{"snippet": dict(title="제목", description="첫 줄\n둘째 줄",
                                           tags=["가", "나"], channelTitle="채널"),
                           "status": status, "processingDetails": {"processingStatus": "succeeded"}}]}

    def invoke(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                code = main(["vid", "--csv", str(self.path), *args], service=self.service)
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue() + stderr.getvalue() + (code if isinstance(code, str) else "")

    def test_read_only_reports_fields_even_when_scheduled(self):
        self.status["publishAt"] = "2030-01-01T00:00:00Z"
        code, output = self.invoke()
        self.assertEqual(code, 0, output)
        for value in ("채널", "2030-01-01T00:00:00Z", "unlisted", "아동용", "합성", "succeeded"):
            self.assertIn(value, output)
        self.videos.update.assert_not_called()

    def test_argument_errors_precede_lookup(self):
        for args in (("--ai", "yes"), ("--public",), ("--apply",)):
            with self.subTest(args=args):
                self.assertNotEqual(self.invoke(*args)[0], 0)
        self.service.videos.assert_not_called()

    def test_missing_or_duplicate_csv_id(self):
        for rows in ((), (self.row, self.row)):
            with self.subTest(count=len(rows)):
                self.write_csv(*rows)
                self.assertNotEqual(self.invoke("--apply", "--ai", "no")[0], 0)
        self.service.videos.assert_not_called()

    def test_empty_lookup(self):
        self.read.return_value = {"items": []}
        code, output = self.invoke("--apply", "--ai", "no")
        self.assertNotEqual(code, 0)
        self.assertIn("조회", output)
        self.videos.update.assert_not_called()

    def test_each_metadata_mismatch_blocks_write(self):
        for key, value in (("title", "제목 "), ("description", "첫 줄\n둘째  줄"),
                           ("tags", ["가"])):
            with self.subTest(key=key):
                self.read.return_value = self.response(self.status)
                self.read.return_value["items"][0]["snippet"][key] = value
                self.assertEqual(self.invoke("--apply", "--ai", "yes")[0], 1)
        self.videos.update.assert_not_called()

    def test_scheduled_video_blocks_apply_even_with_public(self):
        self.status["publishAt"] = "2030-01-01T00:00:00Z"
        for extra in ((), ("--public",)):
            with self.subTest(extra=extra):
                code, output = self.invoke("--apply", "--ai", "no", *extra)
                self.assertNotEqual(code, 0)
                self.assertIn("예약", output)
        self.videos.update.assert_not_called()

    def test_apply_preserves_values_and_checks_fresh_lookup(self):
        expected = dict(self.status, privacyStatus="public", containsSyntheticMedia=True)
        del expected["madeForKids"]
        self.read.side_effect = [self.response(self.status), self.response(expected)]
        update = self.videos.update.return_value.execute
        update.return_value = {"status": {}}
        code, output = self.invoke("--apply", "--ai", "yes", "--public")
        self.assertEqual(code, 0, output)
        self.videos.update.assert_called_once_with(part="status", body={"id": "vid", "status": expected})
        update.assert_called_once_with()
        self.assertEqual(self.read.call_count, 2)
        self.assertEqual([call[0] for call in self.videos.method_calls], ["list", "update", "list"])

    def test_apply_defaults_and_unknown_synthetic_value(self):
        expected = dict(privacyStatus="private", selfDeclaredMadeForKids=False, embeddable=True,
                        license="youtube", publicStatsViewable=True, containsSyntheticMedia=False)
        self.read.side_effect = [self.response({"privacyStatus": "private"}),
                                 self.response(dict(expected, containsSyntheticMedia=None))]
        code, output = self.invoke("--apply", "--ai", "no")
        self.assertEqual(code, 0, output)
        self.assertIn("스튜디오 화면에서 확인", output)
        self.videos.update.assert_called_once_with(part="status", body={"id": "vid", "status": expected})

    def test_apply_fails_if_fresh_status_differs(self):
        for key, wrong in (("privacyStatus", "private"), ("selfDeclaredMadeForKids", False),
                           ("embeddable", True), ("license", "youtube"),
                           ("publicStatsViewable", True), ("containsSyntheticMedia", True)):
            with self.subTest(key=key):
                after = dict(self.status, containsSyntheticMedia=False)
                after[key] = wrong
                self.read.side_effect = [self.response(self.status), self.response(after)]
                self.assertEqual(self.invoke("--apply", "--ai", "no")[0], 1)

    def test_tag_spaces_are_ignored_like_uploader(self):
        self.write_csv(dict(self.row, tags=" 나 ; ; 가"))
        self.assertEqual(self.invoke()[0], 0)

    def test_duplicate_csv_column_stops(self):
        with self.path.open("a+", encoding="utf-8", newline="") as file:
            file.seek(0)
            text = file.read()
            file.truncate(0)
            file.write(text.replace(",url", ",video_id,url", 1))
        self.assertIn("같은 이름", self.invoke()[1])
        self.service.videos.assert_not_called()

    def test_failed_or_rejected_video_blocks_write(self):
        for upload, processing in (("rejected", "succeeded"), ("failed", "failed"), ("uploaded", "terminated")):
            with self.subTest(upload=upload, processing=processing):
                response = self.response(dict(self.status, uploadStatus=upload))
                response["items"][0]["processingDetails"]["processingStatus"] = processing
                self.read.return_value = response
                self.assertEqual(self.invoke()[0], 1)
                self.assertEqual(self.invoke("--apply", "--ai", "no", "--public")[0], 1)
        self.videos.update.assert_not_called()

    def test_failure_found_after_write_returns_error(self):
        after = self.response(dict(self.status, containsSyntheticMedia=False, uploadStatus="rejected"))
        self.read.side_effect = [self.response(self.status), after]
        self.assertEqual(self.invoke("--apply", "--ai", "no")[0], 1)
