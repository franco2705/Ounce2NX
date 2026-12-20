#!/usr/bin/env python3
"""Regression tests for Bananza presets and RomFS backup."""
import hashlib
import os
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

from bananza_ultra import build, CHOICES
from romfs_archive import compress_romfs


ROOT = Path(__file__).resolve().parents[1]


class BananzaPresetTests(unittest.TestCase):
    def test_profile_directory_walk_error_is_not_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "profile"
            source.mkdir()
            destination = root / "generated"

            def failed_walk(path, *, followlinks, onerror):
                self.assertFalse(followlinks)
                onerror(PermissionError("profile directory unreadable"))
                yield path, [], []

            with mock.patch("bananza_ultra.os.walk", side_effect=failed_walk):
                with self.assertRaisesRegex(PermissionError, "profile directory unreadable"):
                    build(source, destination, "ultra")
            self.assertFalse(destination.exists())

    def test_profile_rejects_fifo_before_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "profile"
            source.mkdir()
            fifo = source / "pipe"
            if not hasattr(os, "mkfifo"):
                self.skipTest("FIFO creation unavailable")
            try:
                os.mkfifo(fifo)
            except OSError:
                self.skipTest("FIFO creation not permitted")
            destination = root / "generated"
            with self.assertRaisesRegex(ValueError, "Non-regular game profile entry"):
                build(source, destination, "ultra")
            self.assertFalse(destination.exists())

    def test_presets_are_isolated_and_select_exactly_one_option(self):
        source = ROOT / "games" / "bananza"
        original = (source / "profile.ini").read_bytes()
        for preset, resolution in (("ultra", "640x360"), ("extreme", "512x288")):
            with self.subTest(preset=preset), tempfile.TemporaryDirectory() as tmp:
                destination = Path(tmp) / "generated"
                build(source, destination, preset)
                manifest = (destination / "ULTRA-PRESET.txt").read_text()
                self.assertEqual(len(manifest.splitlines()), 3)
                self.assertEqual(manifest.splitlines()[0], "Preset: " + preset)
                self.assertEqual(manifest.splitlines()[1], "Resolution: " + resolution)
                profile = (destination / "profile.ini").read_text()
                self.assertIn("render = " + resolution, profile)
                self.assertIn("dynamic_floor = " + resolution, profile)
                self.assertIn("texture_size = 128", profile)
                self.assertIn("overclocking = required", profile)
                for filename, (group, selected) in CHOICES.items():
                    lines = (destination / "patches" / filename).read_text().splitlines()
                    options = [line for line in lines if line.startswith("option = " + group + ":")]
                    enabled = [line for line in options if line.split()[3] == "on"]
                    self.assertEqual(len(enabled), 1, filename)
                    self.assertTrue(enabled[0].startswith("option = " + group + ":" + selected + " "), filename)
        self.assertEqual(original, (source / "profile.ini").read_bytes())

    def test_unknown_preset_rejected_without_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            destination = root / "new-parent" / "generated"
            with self.assertRaisesRegex(ValueError, "Unknown preset"):
                build(ROOT / "games" / "bananza", destination, "unknown")
            self.assertFalse(destination.parent.exists())

    def test_invalid_source_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "invalid"
            source.mkdir()
            (source / "profile.ini").write_text("folder = bananza\nrender = 640x360\n")
            destination = root / "output"
            with self.assertRaises((FileNotFoundError, ValueError)):
                build(source, destination, "ultra")
            self.assertFalse(destination.exists())

    def test_symlinked_source_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            alias = root / "alias"
            try:
                alias.symlink_to(ROOT / "games" / "bananza", target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            destination = root / "generated"
            with self.assertRaises(ValueError):
                build(alias, destination, "ultra")
            self.assertFalse(destination.exists())

    def test_folder_declaration_must_not_span_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            source.mkdir()
            (source / "profile.ini").write_text(
                "folder\n= bananza\nrender = 640x360\n", encoding="utf-8"
            )
            output = root / "generated"
            with self.assertRaisesRegex(ValueError, "Bananza folder declaration"):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_duplicate_render_setting_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            shutil.copytree(ROOT / "games" / "bananza", source)
            profile = source / "profile.ini"
            with profile.open("a", encoding="utf-8") as stream:
                stream.write("\nrender = 640x360\n")
            output = root / "generated"
            with self.assertRaisesRegex(ValueError, "duplicate setting: render"):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_render_setting_must_not_span_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            shutil.copytree(ROOT / "games" / "bananza", source)
            profile = source / "profile.ini"
            text = profile.read_text(encoding="utf-8")
            self.assertIn("render = 768x432", text)
            profile.write_text(text.replace("render = 768x432", "render\n= 768x432", 1),
                               encoding="utf-8")
            output = root / "generated"
            with self.assertRaisesRegex(ValueError, "render"):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_duplicate_folder_declaration_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            source.mkdir()
            (source / "profile.ini").write_text("folder = bananza\nfolder = bananza\n")
            with self.assertRaises(ValueError):
                build(source, root / "generated", "ultra")
            self.assertFalse((root / "generated").exists())

    def test_dangling_output_symlink_is_rejected(self):
        source = ROOT / "games" / "bananza"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "generated"
            target = root / "outside"
            try:
                output.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            with self.assertRaises(ValueError):
                build(source, output, "ultra")
            self.assertFalse(target.exists())

    def test_conflicting_folder_declarations_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            source.mkdir()
            (source / "profile.ini").write_text(
                "folder = bananza\nfolder = another-game\n", encoding="utf-8"
            )
            destination = root / "generated"
            with self.assertRaisesRegex(ValueError, "exactly one"):
                build(source, destination, "ultra")
            self.assertFalse(destination.exists())

    def test_patch_option_must_not_span_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            shutil.copytree(ROOT / "games" / "bananza", source)
            patch = source / "patches" / "70-shadow.ini"
            content = patch.read_text(encoding="utf-8")
            self.assertIn("option = shadow:off on", content)
            patch.write_text(
                content.replace("option = shadow:off on",
                                "option = shadow:off\non", 1),
                encoding="utf-8",
            )
            output = root / "generated"
            with self.assertRaises(ValueError):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_multiple_enabled_patch_options_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            shutil.copytree(ROOT / "games" / "bananza", source)
            patch = source / "patches" / "70-shadow.ini"
            content = patch.read_text(encoding="utf-8")
            lines = content.splitlines(keepends=True)
            disabled = [line for line in lines
                        if line.startswith("option = shadow:") and " off" in line]
            self.assertTrue(disabled)
            duplicate = disabled[0].replace(" off", " on", 1)
            patch.write_text(content + "\n" + duplicate, encoding="utf-8")
            output = root / "generated"
            with self.assertRaisesRegex(ValueError, "Ambiguous enabled option"):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_duplicate_selected_patch_option_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game"
            shutil.copytree(ROOT / "games" / "bananza", source)
            patch = source / "patches" / "70-shadow.ini"
            lines = patch.read_text(encoding="utf-8").splitlines(keepends=True)
            selected = [line for line in lines if line.startswith("option = shadow:off ")]
            self.assertEqual(len(selected), 1)
            with patch.open("a", encoding="utf-8") as stream:
                stream.write("\n" + selected[0].replace(" on ", " off ", 1))
            output = root / "generated"
            with self.assertRaisesRegex(ValueError, "exactly one option"):
                build(source, output, "ultra")
            self.assertFalse(output.exists())

    def test_publish_failure_preserves_substituted_destination(self):
        if os.name != "posix":
            self.skipTest("POSIX directory rename scenario")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "generated"
            replacement = root / "replacement"
            replacement.mkdir()
            (replacement / "other-process.txt").write_text("keep", encoding="utf-8")

            def interrupted_rename(staged, destination):
                self.assertEqual(destination, output)
                output.rmdir()
                os.rename(replacement, output)
                raise OSError("simulated publish failure")

            with mock.patch.object(Path, "rename", interrupted_rename):
                with self.assertRaisesRegex(OSError, "simulated publish failure"):
                    build(ROOT / "games" / "bananza", output, "ultra")
            self.assertEqual((output / "other-process.txt").read_text(), "keep")

    def test_posix_profile_publish_is_single_directory_rename(self):
        if os.name != "posix":
            self.skipTest("POSIX-only atomic directory replacement")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "generated"
            original_rename = Path.rename
            rename_calls = []

            def recorded_rename(path, target):
                rename_calls.append((path, target))
                return original_rename(path, target)

            with mock.patch.object(Path, "rename", recorded_rename):
                build(ROOT / "games" / "bananza", output, "ultra")
            self.assertEqual(len(rename_calls), 1)
            self.assertEqual(rename_calls[0][1], output)
            self.assertTrue((output / "ULTRA-PRESET.txt").is_file())

    def test_refuse_overwrite_and_nested_destination(self):
        source = ROOT / "games" / "bananza"
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "output"
            build(source, dest, "ultra")
            with self.assertRaises(FileExistsError):
                build(source, dest, "ultra")
        with self.assertRaises(ValueError):
            build(source, source / "nested-output", "ultra")


class RomfsArchiveTests(unittest.TestCase):
    def test_descriptor_cleanup_failure_preserves_original_error(self):
        from romfs_archive import open_regular_file
        with tempfile.TemporaryDirectory() as tmp:
            member = Path(tmp) / "member.bin"
            member.write_bytes(b"payload")
            real_close = os.close

            def close_then_fail(fd):
                real_close(fd)
                raise OSError("cleanup failure")

            with mock.patch("romfs_archive.os.fstat",
                            side_effect=PermissionError("original fstat failure")):
                with mock.patch("romfs_archive.os.close",
                                side_effect=close_then_fail) as close:
                    with self.assertRaisesRegex(PermissionError, "original fstat failure"):
                        open_regular_file(member)
                    close.assert_called_once()

    def test_archive_integrity_and_source_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            (source / "sub").mkdir(parents=True)
            (source / "empty").mkdir()
            payloads = {"one.bin": b"ABC" * 10000, "sub/two.bin": bytes(range(256)) * 4}
            for name, payload in payloads.items():
                (source / name).write_bytes(payload)
            output = root / "backup.zip"
            with mock.patch.object(zipfile.ZipFile, "testzip", side_effect=AssertionError("redundant ZIP scan")):
                count, size = compress_romfs(source, output)
            self.assertEqual(count, len(payloads))
            self.assertGreater(size, 0)
            with zipfile.ZipFile(output) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("empty/", z.namelist())
                self.assertEqual(z.read("empty/"), b"")
                for name, payload in payloads.items():
                    self.assertEqual(hashlib.sha256(z.read(name)).digest(), hashlib.sha256(payload).digest())
                    self.assertEqual((source / name).read_bytes(), payload)
            with self.assertRaises(FileExistsError):
                compress_romfs(source, output)

    def test_symlinked_romfs_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "file").write_bytes(b"payload")
            alias = root / "alias"
            try:
                alias.symlink_to(source, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            output = root / "backup.zip"
            with self.assertRaises(ValueError):
                compress_romfs(alias, output)
            self.assertFalse(output.exists())

    def test_dangling_archive_output_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "file").write_bytes(b"payload")
            output = root / "backup.zip"
            target = root / "outside.zip"
            try:
                output.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            with self.assertRaises(ValueError):
                compress_romfs(source, output)
            self.assertFalse(target.exists())

    def test_source_replacement_during_compression_rejects_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_copy = shutil.copyfileobj

            def replace_during_copy(src, dst, length=0):
                real_copy(src, dst, length)
                replacement = source / "replacement.tmp"
                replacement.write_bytes(b"original")
                replacement.replace(member)

            with mock.patch("romfs_archive.shutil.copyfileobj", side_effect=replace_during_copy):
                with self.assertRaisesRegex(IOError, "source replaced during compression"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())
            self.assertEqual(member.read_bytes(), b"original")

    def test_source_mutation_during_compression_rejects_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_copy = shutil.copyfileobj

            def mutate_during_copy(src, dst, length=0):
                real_copy(src, dst, length)
                member.write_bytes(b"changed while compressing")

            with mock.patch("romfs_archive.shutil.copyfileobj", side_effect=mutate_during_copy):
                with self.assertRaisesRegex(IOError, "source changed during compression"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_symlink_swap_before_verification_does_not_read_target(self):
        if not hasattr(os, "O_NOFOLLOW"):
            self.skipTest("O_NOFOLLOW unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            outside = root / "private.bin"
            outside.write_bytes(b"do not verify")
            output = root / "backup.zip"
            real_open = os.open
            opens = 0

            def swap_before_verification(path, flags, *args, **kwargs):
                nonlocal opens
                if Path(path) == member:
                    opens += 1
                    if opens == 2:
                        member.unlink()
                        member.symlink_to(outside)
                return real_open(path, flags, *args, **kwargs)

            with mock.patch("romfs_archive.os.open", side_effect=swap_before_verification):
                with self.assertRaises(OSError):
                    compress_romfs(source, output)
            self.assertEqual(opens, 2)
            self.assertFalse(output.exists())
            self.assertEqual(outside.read_bytes(), b"do not verify")

    def test_fifo_swap_before_compression_fails_without_blocking(self):
        if not hasattr(os, "mkfifo") or not hasattr(os, "O_NONBLOCK"):
            self.skipTest("Nonblocking FIFO unsupported")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_open = os.open
            swapped = False

            def swap_to_fifo(path, flags, *args, **kwargs):
                nonlocal swapped
                if Path(path) == member and not swapped:
                    swapped = True
                    member.unlink()
                    os.mkfifo(member)
                    self.assertTrue(flags & os.O_NONBLOCK)
                return real_open(path, flags, *args, **kwargs)

            with mock.patch("romfs_archive.os.open", side_effect=swap_to_fifo):
                with self.assertRaisesRegex(IOError, "Not a regular RomFS file"):
                    compress_romfs(source, output)
            self.assertTrue(swapped)
            self.assertFalse(output.exists())

    def test_symlink_swap_before_compression_does_not_read_target(self):
        if not hasattr(os, "O_NOFOLLOW"):
            self.skipTest("O_NOFOLLOW unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            outside = root / "private.bin"
            outside.write_bytes(b"do not archive")
            output = root / "backup.zip"
            real_open = os.open
            swapped = False

            def swap_before_open(path, flags, *args, **kwargs):
                nonlocal swapped
                if Path(path) == member and not swapped:
                    swapped = True
                    member.unlink()
                    member.symlink_to(outside)
                return real_open(path, flags, *args, **kwargs)

            with mock.patch("romfs_archive.os.open", side_effect=swap_before_open):
                with self.assertRaises(OSError):
                    compress_romfs(source, output)
            self.assertTrue(swapped)
            self.assertFalse(output.exists())
            self.assertEqual(outside.read_bytes(), b"do not archive")

    def test_symlinked_member_is_rejected_before_creating_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "valid.bin").write_bytes(b"valid")
            outside = root / "outside.bin"
            outside.write_bytes(b"must not be archived")
            try:
                (source / "linked.bin").symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable on this platform")
            output = root / "backup.zip"
            with self.assertRaisesRegex(ValueError, "Symlinks"):
                compress_romfs(source, output)
            self.assertFalse(output.exists())
            self.assertEqual(outside.read_bytes(), b"must not be archived")

    def test_directory_entry_changed_to_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "valid.bin").write_bytes(b"valid")
            replaced = source / "child"
            replaced.mkdir()
            output = root / "backup.zip"

            def changed_walk(path, *, followlinks, onerror):
                self.assertFalse(followlinks)
                replaced.rmdir()
                replaced.write_bytes(b"not a directory")
                yield str(source), ["child"], ["valid.bin"]

            with mock.patch("romfs_archive.os.walk", side_effect=changed_walk):
                with self.assertRaisesRegex(ValueError, "directory changed during traversal"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_directory_walk_error_is_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "valid.bin").write_bytes(b"valid")
            output = root / "backup.zip"

            def failed_walk(path, *, followlinks, onerror):
                self.assertFalse(followlinks)
                onerror(PermissionError("directory unreadable"))
                yield path, [], []

            with mock.patch("romfs_archive.os.walk", side_effect=failed_walk):
                with self.assertRaisesRegex(PermissionError, "directory unreadable"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_special_romfs_entry_is_rejected_before_creating_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "valid.bin").write_bytes(b"valid")
            fifo = source / "pipe"
            if not hasattr(os, "mkfifo"):
                self.skipTest("FIFO creation unavailable on this platform")
            try:
                os.mkfifo(fifo)
            except OSError:
                self.skipTest("FIFO creation not permitted on this platform")
            output = root / "backup.zip"
            with self.assertRaisesRegex(ValueError, "Non-regular RomFS entry"):
                compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_symlinked_directory_is_rejected_before_creating_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "valid.bin").write_bytes(b"valid")
            outside = root / "outside"
            outside.mkdir()
            (outside / "secret.bin").write_bytes(b"secret")
            try:
                (source / "linked-dir").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks unavailable on this platform")
            output = root / "backup.zip"
            with self.assertRaisesRegex(ValueError, "Symlinks"):
                compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_empty_romfs_is_rejected_without_creating_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            (source / "empty" / "nested").mkdir(parents=True)
            output = root / "backup.zip"
            with self.assertRaisesRegex(ValueError, "RomFS is empty"):
                compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_nested_empty_directories_survive_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            (source / "nested" / "empty").mkdir(parents=True)
            (source / "other").mkdir()
            (source / "file.bin").write_bytes(b"payload")
            output = root / "backup.zip"
            count, _ = compress_romfs(source, output)
            self.assertEqual(count, 1)
            with zipfile.ZipFile(output) as archive:
                self.assertIn("nested/empty/", archive.namelist())
                self.assertIn("other/", archive.namelist())
                self.assertEqual(archive.read("nested/empty/"), b"")
                self.assertEqual(archive.read("other/"), b"")

    def test_size_mismatch_rejects_archive_before_hashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "file.bin").write_bytes(b"original")
            output = root / "backup.zip"
            original_getinfo = zipfile.ZipFile.getinfo

            def wrong_size(archive, name):
                info = original_getinfo(archive, name)
                if name == "file.bin":
                    info.file_size += 1
                return info

            with mock.patch.object(zipfile.ZipFile, "getinfo", wrong_size):
                with mock.patch("romfs_archive.sha256",
                                side_effect=AssertionError("hash must not run")):
                    with self.assertRaisesRegex(IOError, "Size verification failed"):
                        compress_romfs(source, output)
            self.assertFalse(output.exists())
            self.assertEqual((source / "file.bin").read_bytes(), b"original")

    def test_verification_failure_removes_only_new_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "file.bin").write_bytes(b"original")
            output = root / "backup.zip"
            original_sha256 = hashlib.sha256

            def corrupt_archive_hash(stream):
                digest = original_sha256()
                while True:
                    block = stream.read(1024 * 1024)
                    if not block:
                        break
                    digest.update(block)
                result = digest.digest()
                if isinstance(stream, zipfile.ZipExtFile):
                    return bytes([result[0] ^ 1]) + result[1:]
                return result

            with mock.patch("romfs_archive.sha256", side_effect=corrupt_archive_hash):
                with self.assertRaisesRegex(IOError, "SHA-256 verification failed"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())
            self.assertEqual((source / "file.bin").read_bytes(), b"original")

    def test_in_place_edit_between_compression_and_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_zipfile = zipfile.ZipFile
            calls = 0

            def edit_between_phases(*args, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 2:
                    with member.open("r+b") as stream:
                        stream.write(b"modified")
                    # Ensure the metadata differs even on coarse clocks.
                    st = member.stat()
                    os.utime(member, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
                return real_zipfile(*args, **kwargs)

            with mock.patch("romfs_archive.zipfile.ZipFile",
                            side_effect=edit_between_phases):
                with mock.patch("romfs_archive.sha256",
                                side_effect=AssertionError("hash must not run")):
                    with self.assertRaisesRegex(IOError, "source changed between compression and verification"):
                        compress_romfs(source, output)
            self.assertEqual(calls, 2)
            self.assertFalse(output.exists())

    def test_same_content_replacement_between_compression_and_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_zipfile = zipfile.ZipFile
            calls = 0

            def replace_between_phases(*args, **kwargs):
                nonlocal calls
                calls += 1
                if calls == 2:
                    replacement = source / "replacement.tmp"
                    replacement.write_bytes(b"original")
                    replacement.replace(member)
                return real_zipfile(*args, **kwargs)

            with mock.patch("romfs_archive.zipfile.ZipFile",
                            side_effect=replace_between_phases):
                with self.assertRaisesRegex(IOError, "source replaced during verification"):
                    compress_romfs(source, output)
            self.assertEqual(calls, 2)
            self.assertFalse(output.exists())

    def test_replaced_source_is_rejected_before_verification_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            member = source / "file.bin"
            member.write_bytes(b"original")
            output = root / "backup.zip"
            real_open = os.open
            opens = 0

            def replace_before_verification(path, flags, *args, **kwargs):
                nonlocal opens
                if Path(path) == member:
                    opens += 1
                    fd = real_open(path, flags, *args, **kwargs)
                    if opens == 2:
                        replacement = source / "replacement.tmp"
                        replacement.write_bytes(b"original")
                        replacement.replace(member)
                    return fd
                return real_open(path, flags, *args, **kwargs)

            with mock.patch("romfs_archive.os.open", side_effect=replace_before_verification):
                with mock.patch("romfs_archive.sha256",
                                side_effect=AssertionError("hash must not run")):
                    with self.assertRaisesRegex(IOError, "source replaced during verification"):
                        compress_romfs(source, output)
            self.assertEqual(opens, 2)
            self.assertFalse(output.exists())

    def test_source_mutation_during_verification_rejects_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            original = source / "file.bin"
            original.write_bytes(b"original")
            output = root / "backup.zip"
            from romfs_archive import sha256 as real_sha256

            def mutate_after_source_hash(stream):
                result = real_sha256(stream)
                if not isinstance(stream, zipfile.ZipExtFile):
                    original.write_bytes(b"changed and longer")
                return result

            with mock.patch("romfs_archive.sha256", side_effect=mutate_after_source_hash):
                with self.assertRaisesRegex(IOError, "source changed during verification"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_source_mutation_during_archive_hash_rejects_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            original = source / "file.bin"
            original.write_bytes(b"original")
            output = root / "backup.zip"
            from romfs_archive import sha256 as real_sha256

            def mutate_during_archive_hash(stream):
                result = real_sha256(stream)
                if isinstance(stream, zipfile.ZipExtFile):
                    original.write_bytes(b"changed after source hash")
                return result

            with mock.patch("romfs_archive.sha256", side_effect=mutate_during_archive_hash):
                with self.assertRaisesRegex(IOError, "source changed during verification"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_source_replacement_during_verification_rejects_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            original = source / "file.bin"
            original.write_bytes(b"original")
            output = root / "backup.zip"
            from romfs_archive import sha256 as real_sha256

            def replace_during_archive_hash(stream):
                result = real_sha256(stream)
                if isinstance(stream, zipfile.ZipExtFile):
                    replacement = source / "replacement.tmp"
                    replacement.write_bytes(b"original")
                    replacement.replace(original)
                return result

            with mock.patch("romfs_archive.sha256", side_effect=replace_during_archive_hash):
                with self.assertRaisesRegex(IOError, "source replaced during verification"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())
            self.assertEqual(original.read_bytes(), b"original")

    def test_symlink_substitution_during_verification_rejects_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            original = source / "file.bin"
            original.write_bytes(b"original")
            output = root / "backup.zip"
            from romfs_archive import sha256 as real_sha256

            def replace_with_symlink(stream):
                result = real_sha256(stream)
                if isinstance(stream, zipfile.ZipExtFile):
                    moved = source / "moved.bin"
                    original.rename(moved)
                    try:
                        original.symlink_to(moved)
                    except (OSError, NotImplementedError):
                        moved.rename(original)
                        self.skipTest("Symlinks unavailable on this platform")
                return result

            with mock.patch("romfs_archive.sha256", side_effect=replace_with_symlink):
                with self.assertRaisesRegex(IOError, "source replaced during verification"):
                    compress_romfs(source, output)
            self.assertFalse(output.exists())

    def test_existing_archive_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "romfs"
            source.mkdir()
            (source / "file").write_bytes(b"payload")
            output = root / "backup.zip"
            output.write_bytes(b"existing archive must survive")
            with self.assertRaises(FileExistsError):
                compress_romfs(source, output)
            self.assertEqual(output.read_bytes(), b"existing archive must survive")

    def test_refuse_archive_inside_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "romfs"
            source.mkdir()
            (source / "file").write_text("x")
            with self.assertRaises(ValueError):
                compress_romfs(source, source / "backup.zip")


if __name__ == "__main__":
    unittest.main()
