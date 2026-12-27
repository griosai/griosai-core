import errno
import io
import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from griosai import vault_archive
from griosai.brain import ensure_vault
from griosai.cli import main
from griosai.vault_archive import (
    BACKUP_MANIFEST,
    BACKUP_SCHEMA,
    VaultArchiveError,
    backup_vault,
    restore_vault,
    verify_backup,
)


class VaultArchiveTests(unittest.TestCase):
    def test_restore_progress_on_publication_failure(self) -> None:
        for overwrite in (False, True):
            for failed in (0, 1):
                with self.subTest(overwrite=overwrite, failed=failed), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    archive = backup_vault(_sample_vault(root / "source"), output_path=root / "test.zip")
                    target = ensure_vault(root / "target")
                    flags = ["--overwrite"] if overwrite else []
                    files = [target / name for name in ("notes/daily.md", "dashboards/daily.html", "images/pixel.png")]
                    if overwrite:
                        for path in files:
                            path.write_bytes(b"existing")
                    publish = vault_archive._publish
                    failure = OSError(errno.ENOSPC, "synthetic storage error")

                    def interrupt(staged, destination, *, overwrite):
                        if destination == files[failed]:
                            raise failure
                        publish(staged, destination, overwrite=overwrite)

                    stdout, stderr = io.StringIO(), io.StringIO()
                    with patch.object(vault_archive, "_publish", interrupt), redirect_stdout(stdout), redirect_stderr(stderr):
                        result = main(["restore", str(archive.archive_path), "--vault", str(target), *flags])
                    self.assertEqual(result, 1)
                    self.assertEqual(stdout.getvalue(), "")
                    lines = stderr.getvalue().splitlines()
                    self.assertEqual(lines[0], f"error: {failure}")
                    self.assertEqual(len(lines), 1 + failed)
                    if failed:
                        self.assertIn("1 of 3 files written", lines[1])
                        self.assertNotIn(str(target), lines[1])
                        self.assertNotIn("daily", lines[1])
                        self.assertEqual(files[0].read_bytes(), b"# Daily\n")
                    for path in files[failed:]:
                        if overwrite:
                            self.assertEqual(path.read_bytes(), b"existing")
                        else:
                            self.assertFalse(path.exists())

    def test_restore_progress_on_last_cleanup_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = backup_vault(_sample_vault(root / "source"), output_path=root / "test.zip")
            target = ensure_vault(root / "target")
            unlink = Path.unlink

            def cleanup(path, **kwargs):
                if path.parent == target / "images" and path.name.startswith(".stage."):
                    raise OSError("synthetic cleanup error")
                unlink(path, **kwargs)

            stdout, stderr = io.StringIO(), io.StringIO()
            with patch.object(Path, "unlink", cleanup), redirect_stdout(stdout), redirect_stderr(stderr):
                result = main(["restore", str(archive.archive_path), "--vault", str(target)])
            self.assertEqual(result, 1)
            self.assertEqual(stdout.getvalue(), "")
            error, warning = stderr.getvalue().splitlines()
            self.assertEqual(error, "error: synthetic cleanup error")
            self.assertIn("3 of 3 files written", warning)
            self.assertNotIn("partial", warning.lower())
            self.assertEqual((target / "images" / "pixel.png").read_bytes(), b"png")

    def test_backup_does_not_initialize_a_missing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "missing"
            for overwrite in (False, True):
                with self.assertRaisesRegex(VaultArchiveError, "source"):
                    backup_vault(missing, output_path=root / "backup.zip", overwrite=overwrite)
                self.assertFalse(missing.exists())
                self.assertFalse((root / "backup.zip").exists())

    def test_empty_sources_preserve_existing_backup_but_allow_new_snapshots(self) -> None:
        for kind in ("empty", "skipped", "zero", "stage"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                target = root / "snapshot.zip"
                backup_vault(_sample_vault(root / "old"), output_path=target)
                original = target.read_bytes()
                source = root / "new"
                notes = source / "notes"
                notes.mkdir(parents=True)
                if kind == "skipped":
                    (notes / "link").symlink_to(target)
                elif kind == "zero":
                    (notes / "blank.md").touch()
                elif kind == "stage":
                    (notes / ".stage.abcdefgh.tmp").write_text("interrupted")
                with self.assertRaisesRegex(VaultArchiveError, "new output"):
                    backup_vault(source, output_path=target, overwrite=True)
                snapshot = backup_vault(source, output_path=target)
                self.assertEqual(verify_backup(snapshot.archive_path).file_count, int(kind in ("zero", "stage")))
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(list(source.iterdir()), [notes])

    def test_empty_overwrite_never_replaces_a_late_arrival(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "snapshot.zip"
            vault = ensure_vault(root / "vault")

            def competing_writer(staged):
                result = verify_backup(staged)
                target.write_bytes(b"other backup")
                return result

            with patch.object(vault_archive, "verify_backup", competing_writer):
                with self.assertRaisesRegex(VaultArchiveError, "new output"):
                    backup_vault(vault, output_path=target, overwrite=True)
            self.assertEqual(target.read_bytes(), b"other backup")
            self.assertEqual(list(root.glob(".griosai-*.tmp")), [])
            new = backup_vault(vault, output_path=root / "new.zip", overwrite=True)
            self.assertEqual(verify_backup(new.archive_path).file_count, 0)

    def test_overwrite_restore_refuses_destination_aliases_before_or_after_preflight(self) -> None:
        for parent in (False, True):
            for late in (False, True):
                with self.subTest(parent=parent, late=late), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    archive = backup_vault(_sample_vault(root / "source"), output_path=root / "copy.zip")
                    vault = ensure_vault(root / "destination")
                    notes = vault / "notes"
                    journal = vault / "journal"
                    journal.mkdir()
                    original = journal / "daily.md"
                    original.write_bytes(b"independent entry")

                    def make_alias():
                        if parent:
                            notes.rename(vault / "unused")
                            notes.symlink_to(journal, target_is_directory=True)
                        else:
                            (notes / "daily.md").symlink_to(original)

                    verify = vault_archive._verify_contents

                    def checked(handle, records):
                        verify(handle, records)
                        if late:
                            make_alias()

                    if not late:
                        make_alias()
                    with patch.object(vault_archive, "_verify_contents", checked):
                        with self.assertRaisesRegex(VaultArchiveError, "symlink"):
                            restore_vault(archive.archive_path, vault_dir=vault, overwrite=True)
                    self.assertEqual(original.read_bytes(), b"independent entry")

    def test_new_backup_never_publishes_early_or_removes_a_competing_file(self) -> None:
        for valid in (False, True):
            with self.subTest(valid=valid), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                source = _sample_vault(root / "source")
                target = root / "backup.zip"
                visible = []

                def concurrent_backup(staged):
                    visible.append(target.exists())
                    result = verify_backup(staged)
                    other = root / "other.zip"
                    other.write_bytes(b"independent")
                    os.replace(other, target)
                    if not valid:
                        raise VaultArchiveError("fixture verification failed")
                    return result

                with patch.object(vault_archive, "verify_backup", concurrent_backup):
                    with self.assertRaises(FileExistsError if valid else VaultArchiveError):
                        backup_vault(source, output_path=target)
                self.assertEqual(target.read_bytes(), b"independent")
                self.assertEqual(visible, [False])
                self.assertEqual(set(root.iterdir()), {source, target})

    def test_restore_never_overwrites_a_file_created_after_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = backup_vault(_sample_vault(root / "source"), output_path=root / "copy.zip")
            vault = ensure_vault(root / "destination")
            target = vault / "notes" / "daily.md"
            verify = vault_archive._verify_contents

            def concurrent_edit(handle, records):
                verify(handle, records)
                target.write_bytes(b"newer note")

            with patch.object(vault_archive, "_verify_contents", concurrent_edit):
                with self.assertRaises(FileExistsError):
                    restore_vault(archive.archive_path, vault_dir=vault)
            self.assertEqual(target.read_bytes(), b"newer note")
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_restore_rejects_ambiguous_paths_before_writing_even_with_overwrite(self) -> None:
        for paths in [
            (".",), ("notes//daily.md",), ("notes/./daily.md",),
            ("notes/file.md", "notes/FILE.md"), ("notes/café.md", "notes/cafe\u0301.md"),
            ("notes/folder", "notes/FOLDER/nested.md"),
        ]:
            with self.subTest(paths=paths), tempfile.TemporaryDirectory() as tmp:
                vault = _sample_vault(Path(tmp) / "vault")
                archive = Path(tmp) / "conflict.zip"
                records = [{"path": name, "size": 1, "sha256": hashlib.sha256(b"x").hexdigest()}
                           for name in ("notes/first.md", *paths)]
                with zipfile.ZipFile(archive, "w") as handle:
                    handle.writestr(BACKUP_MANIFEST, json.dumps({"schema": BACKUP_SCHEMA, "files": records}))
                    for row in records:
                        handle.writestr(row["path"], b"x")
                with self.assertRaises(VaultArchiveError):
                    restore_vault(archive, vault_dir=vault, overwrite=True)
                self.assertFalse((vault / "notes" / "first.md").exists())
                self.assertEqual((vault / "notes" / "daily.md").read_bytes(), b"# Daily\n")
                with self.assertRaises(VaultArchiveError):
                    verify_backup(archive)

    def test_backup_detects_same_size_edit_and_preserves_previous_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            vault = _sample_vault(root / "vault")
            destination = root / "last-good.zip"
            backup_vault(vault, output_path=destination)
            previous = destination.read_bytes()
            original_write = zipfile.ZipFile.write

            def edit_before_copy(handle, filename, *, arcname):
                if arcname == "notes/daily.md":
                    Path(filename).write_bytes(b"# Later\n")
                return original_write(handle, filename, arcname=arcname)

            for overwrite in (False, True):
                with self.subTest(overwrite=overwrite):
                    (vault / "notes" / "daily.md").write_bytes(b"# Daily\n")
                    output = destination if overwrite else root / "new.zip"
                    with patch.object(zipfile.ZipFile, "write", edit_before_copy):
                        with self.assertRaisesRegex(VaultArchiveError, "digest mismatch"):
                            backup_vault(vault, output_path=output, overwrite=overwrite)
                    self.assertEqual(destination.read_bytes(), previous)
                    self.assertTrue(verify_backup(destination).ok)
                    self.assertEqual(set(root.iterdir()), {vault, destination})

            backup_vault(vault, output_path=destination, overwrite=True)
            self.assertTrue(verify_backup(destination).ok)
            with zipfile.ZipFile(destination) as handle:
                self.assertEqual(handle.read("notes/daily.md"), b"# Later\n")

    def test_archive_with_repeated_manifest_or_member_is_ambiguous(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = _sample_vault(root / "source")
            for member in (BACKUP_MANIFEST, "notes/daily.md"):
                with self.subTest(member=member):
                    archive = backup_vault(source, output_path=root / "copy.zip").archive_path
                    with zipfile.ZipFile(archive, "a") as handle:
                        body = handle.read(member)
                        with self.assertWarns(UserWarning):
                            handle.writestr(member, body)
                    with self.assertRaisesRegex(VaultArchiveError, "duplicate"):
                        verify_backup(archive)
                    with self.assertRaisesRegex(VaultArchiveError, "duplicate"):
                        restore_vault(archive, vault_dir=root / "restored")

    def test_restore_checks_the_last_digest_before_writing_the_first_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            existing = vault / "notes" / "daily.md"
            new = vault / "notes" / "new.md"
            archive = root / "changed.zip"
            records = [
                {"path": path, "size": 4, "sha256": hashlib.sha256(b"text").hexdigest()}
                for path in ("notes/daily.md", "notes/new.md", "notes/last.md")
            ]
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr(BACKUP_MANIFEST, json.dumps({"schema": BACKUP_SCHEMA, "files": records}))
                for record in records:
                    handle.writestr(record["path"], b"oops" if record is records[-1] else b"text")
            with self.assertRaisesRegex(VaultArchiveError, "digest mismatch"):
                restore_vault(archive, vault_dir=vault, overwrite=True)
            self.assertEqual(existing.read_bytes(), b"# Daily\n")
            self.assertFalse(new.exists())

    def test_backup_and_restore_round_trip_without_absolute_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            archive = backup_vault(vault, output_path=root / "backups")
            restored = root / "restored"

            result = restore_vault(archive.archive_path, vault_dir=restored)

            self.assertEqual(result.file_count, 3)
            self.assertEqual((restored / "notes" / "daily.md").read_text(encoding="utf-8"), "# Daily\n")
            self.assertEqual((restored / "dashboards" / "daily.html").read_text(encoding="utf-8"), "<h1>Daily</h1>\n")
            self.assertEqual((restored / "images" / "pixel.png").read_bytes(), b"png")

            with zipfile.ZipFile(archive.archive_path) as handle:
                manifest = json.loads(handle.read(BACKUP_MANIFEST).decode("utf-8"))
            self.assertEqual(manifest["schema"], BACKUP_SCHEMA)
            encoded = json.dumps(manifest)
            self.assertNotIn(str(root), encoded)
            self.assertEqual(
                sorted(item["path"] for item in manifest["files"]),
                ["dashboards/daily.html", "images/pixel.png", "notes/daily.md"],
            )

            verified = verify_backup(archive.archive_path)
            self.assertTrue(verified.ok)
            self.assertEqual(verified.file_count, 3)
            self.assertEqual(verified.total_bytes, archive.total_bytes)

    def test_restore_preserves_long_dashboard_names(self) -> None:
        for length in (242, 255):
            for overwrite in (False, True):
                with self.subTest(length=length, overwrite=overwrite), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    source = ensure_vault(root / "source")
                    name = "x" * (length - len(".html")) + ".html"
                    data = b"<h1>Report</h1>"
                    (source / "dashboards" / name).write_bytes(data)
                    archive = backup_vault(source, output_path=root / "copy.zip")
                    self.assertTrue(verify_backup(archive.archive_path).ok)
                    restored = ensure_vault(root / "restored")
                    target = restored / "dashboards" / name
                    if overwrite:
                        target.write_bytes(b"previous")

                    result = restore_vault(archive.archive_path, vault_dir=restored, overwrite=overwrite)

                    self.assertEqual(result.file_count, 1)
                    self.assertEqual(result.overwritten_count, int(overwrite))
                    self.assertEqual(result.total_bytes, len(data))
                    self.assertEqual(target.read_bytes(), data)
                    self.assertEqual(list(target.parent.iterdir()), [target])

    def test_backup_allocates_unique_archive_without_clobbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            exact = root / "vault.zip"
            exact.write_text("do not replace", encoding="utf-8")

            result = backup_vault(vault, output_path=exact)

            self.assertNotEqual(result.archive_path, exact)
            self.assertEqual(exact.read_text(encoding="utf-8"), "do not replace")
            self.assertTrue(result.archive_path.name.startswith("vault-"))

    def test_backup_rejects_output_inside_vault(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = _sample_vault(Path(tmp) / "vault")

            with self.assertRaises(VaultArchiveError):
                backup_vault(vault, output_path=vault / "inbox" / "backup.zip")

    def test_restore_refuses_existing_files_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            archive = backup_vault(vault, output_path=root / "vault.zip")
            restored = _sample_vault(root / "restored")

            with self.assertRaises(FileExistsError):
                restore_vault(archive.archive_path, vault_dir=restored)

            result = restore_vault(archive.archive_path, vault_dir=restored, overwrite=True)
            self.assertGreater(result.overwritten_count, 0)

    def test_restore_rejects_path_traversal_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            manifest = {
                "schema": BACKUP_SCHEMA,
                "files": [
                    {
                        "path": "../evil.md",
                        "size": 4,
                        "sha256": "0" * 64,
                    }
                ],
            }
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr(BACKUP_MANIFEST, json.dumps(manifest))
                handle.writestr("../evil.md", "evil")

            with self.assertRaises(VaultArchiveError):
                restore_vault(archive, vault_dir=Path(tmp) / "vault")

    def test_restore_rejects_invalid_zip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "not-a-zip.zip"
            archive.write_text("not a zip", encoding="utf-8")

            with self.assertRaises(VaultArchiveError):
                restore_vault(archive, vault_dir=Path(tmp) / "vault")

    def test_restore_rejects_digest_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad-digest.zip"
            body = b"safe"
            manifest = {
                "schema": BACKUP_SCHEMA,
                "files": [
                    {
                        "path": "notes/safe.md",
                        "size": len(body),
                        "sha256": hashlib.sha256(b"different").hexdigest(),
                    }
                ],
            }
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr(BACKUP_MANIFEST, json.dumps(manifest))
                handle.writestr("notes/safe.md", body)

            with self.assertRaises(VaultArchiveError):
                restore_vault(archive, vault_dir=Path(tmp) / "vault")
            with self.assertRaises(VaultArchiveError):
                verify_backup(archive)

    def test_restore_rejects_unexpected_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "unexpected.zip"
            body = b"safe"
            manifest = {
                "schema": BACKUP_SCHEMA,
                "files": [
                    {
                        "path": "notes/safe.md",
                        "size": len(body),
                        "sha256": hashlib.sha256(body).hexdigest(),
                    }
                ],
            }
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr(BACKUP_MANIFEST, json.dumps(manifest))
                handle.writestr("notes/safe.md", body)
                handle.writestr("notes/extra.md", "extra")

            with self.assertRaises(VaultArchiveError):
                restore_vault(archive, vault_dir=Path(tmp) / "vault")

    def test_backup_skips_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            try:
                os.symlink(root / "outside.txt", vault / "notes" / "outside.md")
            except OSError:
                self.skipTest("symlink creation is not available")

            result = backup_vault(vault, output_path=root / "vault.zip")

            self.assertEqual(result.skipped_count, 1)
            with zipfile.ZipFile(result.archive_path) as handle:
                self.assertNotIn("notes/outside.md", handle.namelist())
            self.assertEqual(verify_backup(result.archive_path).skipped_count, 1)
            restored = root / "restored"
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["restore", str(result.archive_path), "--vault", str(restored)]), 0)
            self.assertEqual(json.loads(output.getvalue())["skipped_count"], 1)
            self.assertNotIn("outside.md", output.getvalue())
            self.assertFalse((restored / "notes" / "outside.md").is_symlink())

    def test_restore_distinguishes_only_skipped_from_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = ensure_vault(root / "source")
            (vault / "notes" / "large.md").write_bytes(b"12345")
            with patch.object(vault_archive, "MAX_BACKUP_FILE_BYTES", 4):
                backup = backup_vault(vault, output_path=root / "source.zip")
            self.assertEqual(backup.skipped_count, 1)
            restored = restore_vault(backup.archive_path, vault_dir=root / "target")
            self.assertEqual(restored.file_count, 0)
            self.assertEqual(restored.skipped_count, 1)
            self.assertEqual(restored.as_dict()["skipped_count"], 1)

    def test_legacy_or_malformed_skip_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            body = b"note"
            record = {"path": "notes/n.md", "size": len(body), "sha256": hashlib.sha256(body).hexdigest()}
            for i, fields in enumerate(({}, {"skipped": None}, {"skipped": "one"}, {"skipped": {}})):
                with self.subTest(fields=fields):
                    archive = root / f"{i}.zip"
                    target = root / f"target-{i}"
                    with zipfile.ZipFile(archive, "w") as handle:
                        manifest = {"schema": BACKUP_SCHEMA, "files": [record], **fields}
                        handle.writestr(BACKUP_MANIFEST, json.dumps(manifest))
                        handle.writestr("notes/n.md", body)
                    if fields:
                        with self.assertRaisesRegex(VaultArchiveError, "skipped"):
                            verify_backup(archive)
                        with self.assertRaisesRegex(VaultArchiveError, "skipped"):
                            restore_vault(archive, vault_dir=target)
                        self.assertFalse((target / "notes" / "n.md").exists())
                    else:
                        self.assertEqual(verify_backup(archive).skipped_count, 0)
                        self.assertEqual(restore_vault(archive, vault_dir=target).skipped_count, 0)

    def test_cli_backup_and_restore_emit_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vault = _sample_vault(root / "vault")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    main(["backup", "--vault", str(vault), "--output", str(root / "backup.zip")]),
                    0,
                )
            backup = json.loads(output.getvalue())
            self.assertEqual(backup["file_count"], 3)

            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["verify-backup", backup["archive_path"]]), 0)
            verified = json.loads(output.getvalue())
            self.assertTrue(verified["ok"])
            self.assertEqual(verified["file_count"], 3)

            restored = root / "restored"
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    main(["restore", backup["archive_path"], "--vault", str(restored)]),
                    0,
                )
            restore = json.loads(output.getvalue())
            self.assertEqual(restore["file_count"], 3)
            self.assertEqual(restore["skipped_count"], 0)
            self.assertTrue((restored / "notes" / "daily.md").exists())


def _sample_vault(path: Path) -> Path:
    vault = ensure_vault(path)
    (vault / "notes" / "daily.md").write_text("# Daily\n", encoding="utf-8")
    (vault / "dashboards" / "daily.html").write_text("<h1>Daily</h1>\n", encoding="utf-8")
    (vault / "images" / "pixel.png").write_bytes(b"png")
    return vault


if __name__ == "__main__":
    unittest.main()
