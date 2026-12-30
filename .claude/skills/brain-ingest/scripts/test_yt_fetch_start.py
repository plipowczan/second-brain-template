import io
import os
import sys
import tempfile
import unittest
from unittest import mock

import yt_fetch
from yt_fetch import YTFetchError


URL = "https://youtu.be/abc12345678"


class TestYtDlpCommandCannotStart(unittest.TestCase):
    """$YT_DLP_CMD is used without probing, so a wrong one fails at the first yt-dlp call.

    That is a fetch error (exit 3, "yt-dlp not found"), not an OSError traceback.
    """

    def setUp(self):
        missing = os.path.join(tempfile.gettempdir(), "no-such-yt-dlp.exe")
        env = mock.patch.dict(os.environ, {"YT_DLP_CMD": f'"{missing}"'})
        env.start()
        self.addCleanup(env.stop)
        yt_fetch.yt_dlp_cmd.cache_clear()
        self.addCleanup(yt_fetch.yt_dlp_cmd.cache_clear)

    def test_fetch_metadata(self):
        with self.assertRaisesRegex(YTFetchError, "yt-dlp not found: .*fix YT_DLP_CMD"):
            yt_fetch.fetch_metadata(URL)

    def test_fetch_captions(self):
        with self.assertRaisesRegex(YTFetchError, "yt-dlp not found: .*fix YT_DLP_CMD"):
            yt_fetch.fetch_captions_vtt(URL, langs=("en",))

    def test_whisper_audio(self):
        # Get past the ffmpeg and whisper.cpp checks to the yt-dlp audio download.
        whisper = {"WHISPER_CPP_BIN": sys.executable, "WHISPER_MODEL": yt_fetch.__file__}
        with mock.patch.dict(os.environ, whisper), \
                mock.patch.object(yt_fetch, "find_program", return_value="ffmpeg"):
            with self.assertRaisesRegex(YTFetchError, "yt-dlp not found: .*fix YT_DLP_CMD"):
                yt_fetch.transcribe_with_whisper(URL)

    def test_main_exits_3(self):
        with tempfile.TemporaryDirectory() as out, \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(yt_fetch.main([URL, "--out-dir", out]), 3)
        self.assertIn("yt-dlp not found", err.getvalue())


class TestWhereYtDlpRuns(unittest.TestCase):
    """yt-dlp starts ffmpeg and other helpers by name, and Windows looks for such a name in
    the current folder first: yt-dlp must not run in the owner's base."""

    def folders(self, env):
        seen = []

        def run(cmd, **kw):
            cwd = kw.get("cwd")
            seen.append((cwd, None if cwd is None else os.listdir(cwd)))
            return mock.Mock(stdout='{"id": "abc"}', stderr="", returncode=0)

        with mock.patch.dict(os.environ, env), \
                mock.patch.object(yt_fetch, "yt_dlp_cmd", return_value=("yt-dlp",)), \
                mock.patch.object(yt_fetch.subprocess, "run", side_effect=run):
            yt_fetch.fetch_metadata(URL)
            yt_fetch.fetch_captions_vtt(URL, langs=("en",))
        return seen

    def test_in_an_empty_folder_that_is_deleted(self):
        seen = self.folders({"YT_DLP_CMD": ""})
        self.assertEqual([names for _, names in seen], [[], []])
        for cwd, _ in seen:
            self.assertFalse(os.path.exists(cwd))

    def test_the_owners_own_command_runs_where_it_did(self):
        self.assertEqual(self.folders({"YT_DLP_CMD": "tools/yt-dlp"}), [(None, None)] * 2)


if __name__ == "__main__":
    unittest.main()
