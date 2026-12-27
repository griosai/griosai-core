import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from griosai.brain import AnalysisRecord
from griosai.cli import main
from griosai.dashboard import list_dashboards, render_dashboard, write_dashboard
from griosai.server import _resolve_api_image_path


class DashboardTests(unittest.TestCase):
    def test_interrupted_analysis_and_agent_html_never_appear_in_the_listing(self) -> None:
        for command in ("add-analysis", "agent-dashboard"):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as tmp:
                vault = Path(tmp).resolve() / "vault"
                folder = vault / "dashboards"
                folder.mkdir(parents=True)
                original = folder / "daily.html"
                original.write_text("manual page", encoding="utf-8")
                args = [command, "--vault", str(vault)]
                if command == "add-analysis":
                    source = Path(tmp) / "analysis.json"
                    source.write_text(json.dumps({"title": "Daily", "summary": "Retry"}))
                    args += ["--json-file", str(source)]

                open_file = Path.open
                during = []

                def interrupt_write(path, mode="r", *args, **kwargs):
                    handle = open_file(path, mode, *args, **kwargs)
                    if path.parent == folder and mode == "x":
                        write = handle.write

                        def partial(text):
                            write(text[:90])
                            handle.flush()
                            during.extend(row["name"] for row in list_dashboards(vault))
                            raise KeyboardInterrupt

                        handle.write = partial
                    return handle

                with patch.object(Path, "open", interrupt_write), redirect_stderr(io.StringIO()):
                    self.assertEqual(main(args), 130)
                self.assertEqual(during, ["daily.html"])
                self.assertEqual(list(folder.iterdir()), [original])
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(args), 0)
                self.assertEqual(original.read_text(), "manual page")
                [published] = set(folder.iterdir()) - {original}
                self.assertEqual(published.suffix, ".html")
                self.assertTrue(published.read_text().rstrip().endswith("</html>"))
                self.assertEqual(published.stat().st_mode, original.stat().st_mode)

    def test_replaced_staging_file_is_not_published_or_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            folder = vault / "dashboards"

            def replace_stage(_fd):
                [staged] = folder.iterdir()
                staged.rename(vault / "still-owned")
                staged.write_text("another writer")

            with patch.object(os, "fsync", replace_stage):
                with self.assertRaises(OSError):
                    write_dashboard(vault, AnalysisRecord(title="Daily", summary="test"))
            [other] = folder.iterdir()
            self.assertEqual(other.read_text(), "another writer")
            self.assertEqual(list_dashboards(vault), [])

    def test_failed_publication_leaves_no_html_or_staging_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            record = AnalysisRecord(title="Daily", summary="test")
            for operation in ("fsync", "link"):
                with self.subTest(operation=operation), patch.object(os, operation, side_effect=OSError):
                    with self.assertRaises(OSError):
                        write_dashboard(vault, record)
                    self.assertEqual(list((vault / "dashboards").iterdir()), [])

    def test_dashboard_escapes_model_content(self) -> None:
        html = render_dashboard(
            AnalysisRecord(
                title="<script>alert(1)</script>",
                summary="Summary <b>bold</b>",
                observations=["<img src=x onerror=alert(1)>"],
                actions=["Use localhost"],
            )
        )
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", html)

    def test_write_dashboard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = write_dashboard(
                Path(tmp),
                AnalysisRecord(title="Phase 0", summary="Works"),
            )
            self.assertTrue(path.exists())
            self.assertEqual(path.name, "phase-0.html")
            dashboards = list_dashboards(Path(tmp))
            self.assertEqual(dashboards[0]["url"], "/dashboards/phase-0.html")
            self.assertNotIn("path", dashboards[0])

    def test_list_dashboards_quotes_manual_filenames_and_skips_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            dashboards_dir = vault / "dashboards"
            dashboards_dir.mkdir()
            manual = dashboards_dir / "manual report.html"
            manual.write_text("<!doctype html>", encoding="utf-8")
            target = vault / "linked-target.html"
            target.write_text("<!doctype html>", encoding="utf-8")
            (dashboards_dir / "linked.html").symlink_to(target)

            dashboards = list_dashboards(vault)

            self.assertEqual(dashboards, [{"name": "manual report.html", "url": "/dashboards/manual%20report.html"}])

    def test_rest_image_path_must_stay_in_vault_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "vault"
            image = vault / "images" / "sample.png"
            image.parent.mkdir(parents=True)
            image.write_bytes(b"fake")
            self.assertEqual(_resolve_api_image_path(vault, str(image)), image.resolve())
            with self.assertRaises(ValueError):
                _resolve_api_image_path(vault, str(Path(tmp) / "outside.png"))


if __name__ == "__main__":
    unittest.main()
