from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest import mock

import test_codex_tmp as fixtures
from test_codex_tmp import load_script_module


class RetentionTest(unittest.TestCase):
    setUp = fixtures.CodexTmpTest.setUp
    tearDown = fixtures.CodexTmpTest.tearDown
    write_config = fixtures.CodexTmpTest.write_config

    def context(self):
        self.module = load_script_module()
        self.patch = mock.patch.dict(os.environ, self.env)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.paths = self.module.Paths()
        self.paths.prepare()
        self.policy = {**self.module.DEFAULT_CONFIG, **self.config_data,
                       'maintenance_mode': 'retention', 'retention_batch_size': 100}
        self.process = mock.patch.object(self.module, 'process_blockers', return_value=[])
        self.process.start()
        self.addCleanup(self.process.stop)

    def old(self, path: Path):
        timestamp = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=40)).timestamp()
        if path.is_dir():
            for child in sorted(path.rglob('*'), reverse=True):
                os.utime(child, (timestamp, timestamp), follow_symlinks=False)
        os.utime(path, (timestamp, timestamp), follow_symlinks=False)

    def task(self, name='task'):
        path = self.root / name
        path.mkdir()
        (path / 'evidence.txt').write_text('unique ordinary content')
        self.old(path)
        return path

    def test_unmanaged_old_task_roundtrip_and_recent_protection(self):
        self.context()
        task = self.task()
        planned = self.module.retention_task(self.paths, self.policy, task, dry_run=True)
        self.assertEqual(planned['action'], 'quarantine')
        self.assertFalse((task / self.module.MANIFEST_NAME).exists())
        result = self.module.retention_task(self.paths, self.policy, task, dry_run=False)
        entry = Path(result['destination'])
        self.assertFalse(task.exists())
        manifest = self.module.load_manifest(entry)
        self.module.restore_quarantine_entry(self.paths, entry, manifest)
        self.assertEqual((task / 'evidence.txt').read_text(), 'unique ordinary content')
        self.assertEqual(self.module.retention_task(self.paths, self.policy, task, dry_run=False)['action'], 'preserve')

    def test_file_roundtrip_and_full_fingerprint(self):
        self.context()
        file = self.root / 'old.log'
        file.write_bytes(b'ordinary output')
        self.old(file)
        result = self.module.retention_task(self.paths, self.policy, file, dry_run=False)
        entry = Path(result['destination'])
        manifest = self.module.load_manifest(entry)
        self.assertEqual(manifest['fingerprint'], self.module.fingerprint(entry))
        self.module.restore_quarantine_entry(self.paths, entry, manifest)
        self.assertEqual(file.read_bytes(), b'ordinary output')
        self.assertFalse(entry.exists())

    def test_seven_day_quarantine_then_actual_purge(self):
        self.context()
        task = self.task()
        entry = Path(self.module.retention_task(self.paths, self.policy, task, dry_run=False)['destination'])
        manifest = self.module.load_manifest(entry)
        policy = {**self.policy, 'quarantine_days': 7, 'purge_pending_hours': 0}
        self.assertIsNone(self.module.purge_quarantine_entry(self.paths, policy, entry, manifest, False))
        manifest['quarantined_at'] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=8)).isoformat()
        self.module.write_manifest(entry, manifest)
        self.module.purge_quarantine_entry(self.paths, policy, entry, manifest, False)
        manifest = self.module.load_manifest(entry)
        self.assertIsNotNone(self.module.purge_quarantine_entry(self.paths, policy, entry, manifest, False))
        self.assertFalse(entry.exists())

    def test_quarantine_changed_scratch_is_not_purged(self):
        self.context()
        task = self.task()
        (task / 'scratch').mkdir()
        (task / 'scratch' / 'unique').write_text('before')
        self.old(task)
        entry = Path(self.module.retention_task(self.paths, self.policy, task, dry_run=False)['destination'])
        manifest = self.module.load_manifest(entry)
        (entry / 'scratch' / 'unique').write_text('after')
        manifest['quarantined_at'] = '2000-01-01T00:00:00+00:00'
        self.module.write_manifest(entry, manifest)
        result = self.module.purge_quarantine_entry(self.paths, {**self.policy, 'quarantine_days': 7}, entry, manifest, False)
        self.assertIsNone(result)
        self.assertTrue(entry.exists())

    def test_full_fingerprint_includes_nested_manifest_name(self):
        self.context()
        task = self.task()
        nested = task / 'nested'
        nested.mkdir()
        (nested / self.module.MANIFEST_NAME).write_text('before')
        before = self.module.fingerprint(task, complete=True)
        (nested / self.module.MANIFEST_NAME).write_text('after')
        self.assertNotEqual(before, self.module.fingerprint(task, complete=True))

    def test_fair_cursor_moves_past_blocked_task(self):
        self.context()
        first = self.task('a')
        second = self.task('b')
        os.utime(first, None)
        self.policy['retention_batch_size'] = 1
        self.module.command_retention(self.paths, self.policy)
        self.module.command_retention(self.paths, self.policy)
        self.assertTrue(first.exists())
        self.assertFalse(second.exists())

    def test_active_process_preserves_whole_task(self):
        self.context()
        task = self.task()
        with mock.patch.object(self.module, 'process_blockers', return_value=['busy']):
            result = self.module.retention_task(self.paths, self.policy, task, dry_run=False)
        self.assertEqual(result['blockers'], ['busy'])
        self.assertTrue(task.exists())

    def test_recent_descendant_protects_old_parent(self):
        self.context()
        task = self.task()
        (task / 'evidence.txt').write_text('new content')
        result = self.module.retention_task(self.paths, self.policy, task, dry_run=False)
        self.assertEqual(result['action'], 'preserve')

    def test_changed_during_inspection_is_not_quarantined(self):
        self.context()
        task = self.task()
        real = self.module.reproducible_directories
        def change(path):
            (task / 'evidence.txt').write_text('recent update')
            return real(path)
        with mock.patch.object(self.module, 'reproducible_directories', side_effect=change):
            result = self.module.retention_task(self.paths, self.policy, task, dry_run=False)
        self.assertEqual(result['action'], 'preserve')
        self.assertTrue(task.exists())

    def test_file_staging_crash_recovers_original(self):
        self.context()
        file = self.root / 'old.log'
        file.write_text('saved')
        self.old(file)
        rename = self.module.os.rename
        def crash(source, destination):
            rename(source, destination)
            raise KeyboardInterrupt('crash after rename')
        with mock.patch.object(self.module.os, 'rename', side_effect=crash):
            with self.assertRaises(KeyboardInterrupt):
                self.module.retention_task(self.paths, self.policy, file, dry_run=False)
        self.assertFalse(file.exists())
        self.module.reconcile_retention_files(self.paths)
        self.assertEqual(file.read_text(), 'saved')
        self.assertFalse(list(self.root.glob('.retention-file-*')))

    def test_file_restore_crash_is_reentrant(self):
        self.context()
        file = self.root / 'old.log'
        file.write_text('saved')
        self.old(file)
        entry = Path(self.module.retention_task(self.paths, self.policy, file, dry_run=False)['destination'])
        with mock.patch.object(self.module, 'finish_file_restore', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.module.restore_quarantine_entry(self.paths, entry, self.module.load_manifest(entry))
        self.module.reconcile_retention_files(self.paths)
        self.assertEqual(file.read_text(), 'saved')
        self.assertFalse(entry.exists())

    def test_output_tracked_by_parent_is_preserved_and_git_metadata_pruned(self):
        self.context()
        task = self.task()
        subprocess.run(['git', 'init', '-q', str(task)], check=True)
        output = task / 'node_modules'
        output.mkdir()
        (output / 'unique.txt').write_text('source')
        subprocess.run(['git', '-C', str(task), 'add', 'node_modules/unique.txt'], check=True)
        (task / '.git' / 'node_modules').mkdir()
        self.assertEqual(self.module.reproducible_directories(task), [output])
        result = self.module.clean_reproducible_outputs(self.paths, task, {}, retention=True)
        self.assertTrue(output.exists())
        self.assertIn('tracked', result['blocked'][0]['reason'])

    def test_dirty_parent_does_not_protect_untracked_output(self):
        self.context()
        task = self.task()
        subprocess.run(['git', 'init', '-q', str(task)], check=True)
        output = task / 'node_modules'
        output.mkdir()
        (output / 'package.json').write_text('{}')
        self.old(task)
        result = self.module.retention_task(self.paths, self.policy, task, dry_run=False)
        self.assertEqual(result['action'], 'outputs-cleaned')
        self.assertFalse(output.exists())
        self.assertTrue((task / 'evidence.txt').exists())
        self.assertTrue((task / '.git').exists())

    def test_volume_identity_retries_one_cold_start_timeout(self):
        module = load_script_module()
        import plistlib
        replies = [subprocess.CompletedProcess([], 0, 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/disk3s1 10 1 9 10% /\n', ''),
                   subprocess.TimeoutExpired('diskutil', 5),
                   subprocess.CompletedProcess([], 0, plistlib.dumps({'VolumeUUID': 'CANARY-UUID'}), b'')]
        with mock.patch.object(module.subprocess, 'run', side_effect=replies) as run:
            self.assertEqual(module.stable_volume_identity(Path('/tmp'), 123), 'volume-uuid:canary-uuid')
            self.assertEqual(run.call_args.kwargs['timeout'], 15)

    def test_actual_open_file_is_protected(self):
        self.context()
        self.process.stop()
        file = self.root / 'open.log'
        file.write_text('still in use')
        self.assertEqual(self.module.process_blockers(file), [])
        with file.open('rb'):
            self.assertTrue(self.module.process_blockers(file))

    def test_unrelated_lsof_warning_only_is_ignored(self):
        module = load_script_module()
        warning = 'lsof: WARNING: can\'t stat() smbfs file system /Volumes/offline\n      Output information may be incomplete.\n      assuming "dev=1234" from mount table\n'
        self.assertFalse(module.lsof_relevant_errors(warning, Path('/private/tmp/task')))
        self.assertTrue(module.lsof_relevant_errors(warning.replace('smbfs', 'apfs'), Path('/private/tmp/task')))
        self.assertTrue(module.lsof_relevant_errors(warning, Path('/Volumes/offline/task')))
        self.assertTrue(module.lsof_relevant_errors(warning + 'other error', Path('/private/tmp/task')))
        self.assertTrue(module.lsof_relevant_errors(warning.splitlines()[0], Path('/private/tmp/task')))


if __name__ == '__main__':
    unittest.main()
