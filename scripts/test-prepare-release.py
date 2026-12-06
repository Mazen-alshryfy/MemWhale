#!/usr/bin/env python3
"""Offline tests for scripts/prepare-release.py; never modifies repository files."""
import datetime
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_prepare_release():
    spec = importlib.util.spec_from_file_location('prepare_release', ROOT / 'scripts/prepare-release.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PrepareReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_prepare_release()

    def test_every_month_table_has_twelve_entries(self):
        expected_locales = {'en', 'ar', 'de', 'fr', 'zh-CN', 'zh-TW', 'ko', 'ja', 'es', 'pt-BR'}
        self.assertEqual(set(self.mod.LOCALES), expected_locales)
        for locale, names in self.mod.MONTHS.items():
            self.assertEqual(len(names.split()), 12, f'{locale} must define 12 months')

    def test_long_date_all_ten_locales_across_months(self):
        dec5 = datetime.date(2026, 12, 5)
        self.assertEqual(self.mod.long_date(dec5, 'en'), 'December 5, 2026')
        self.assertEqual(self.mod.long_date(dec5, 'ar'), '5 ديسمبر 2026')
        self.assertEqual(self.mod.long_date(dec5, 'de'), '5. Dezember 2026')
        self.assertEqual(self.mod.long_date(dec5, 'fr'), '5 décembre 2026')
        self.assertEqual(self.mod.long_date(dec5, 'es'), '5 de diciembre de 2026')
        self.assertEqual(self.mod.long_date(dec5, 'pt-BR'), '5 de dezembro de 2026')
        self.assertEqual(self.mod.long_date(dec5, 'zh-CN'), '2026 年 12 月 5 日')
        self.assertEqual(self.mod.long_date(dec5, 'zh-TW'), '2026 年 12 月 5 日')
        self.assertEqual(self.mod.long_date(dec5, 'ja'), '2026 年 12 月 5 日')
        self.assertEqual(self.mod.long_date(dec5, 'ko'), '2026년 12월 5일')

        jan1 = datetime.date(2027, 1, 1)
        self.assertEqual(self.mod.long_date(jan1, 'fr'), '1er janvier 2027')
        self.assertEqual(self.mod.long_date(jan1, 'en'), 'January 1, 2027')
        self.assertEqual(self.mod.long_date(jan1, 'ar'), '1 يناير 2027')

        aug15 = datetime.date(2027, 8, 15)
        self.assertEqual(self.mod.long_date(aug15, 'es'), '15 de agosto de 2027')
        self.assertEqual(self.mod.long_date(aug15, 'pt-BR'), '15 de agosto de 2027')
        self.assertEqual(self.mod.long_date(aug15, 'de'), '15. August 2027')
        self.assertEqual(self.mod.long_date(aug15, 'ar'), '15 أغسطس 2027')

    def test_main_rejects_invalid_version_or_duplicate_name(self):
        current = self.mod.re.search(
            r'^version = "([^"]+)"', (ROOT / 'crates/mw-cli/Cargo.toml').read_text(encoding='utf-8'), self.mod.re.M
        ).group(1)
        heading = (ROOT / f'docs/releases/{current}.md').read_text(encoding='utf-8').splitlines()[0]
        current_name = heading.split('—', 1)[1].strip()

        for args in (['prepare-release.py', '1.0', 'New'], ['prepare-release.py', current, 'New'], ['prepare-release.py', '99.0.0', current_name]):
            with patch.object(sys, 'argv', args):
                with self.assertRaises(SystemExit):
                    self.mod.main()

    def test_prepare_release_temp_copy_keeps_versions_consistent(self):
        mod = load_prepare_release()
        with tempfile.TemporaryDirectory(prefix='mw-prepare-release-') as tmp:
            copy_root = Path(tmp) / 'repo'
            shutil.copytree(ROOT, copy_root, ignore=shutil.ignore_patterns('.git', 'target', 'node_modules'))
            mod.ROOT = copy_root
            calls = []

            def fake_run(cmd, cwd=None, check=None):
                calls.append((cmd, cwd))
                return None

            with patch.object(mod.subprocess, 'run', fake_run):
                with patch.object(sys, 'argv', ['prepare-release.py', '99.0.0', 'Temp Release', '--date', '2027-01-01']):
                    mod.main()

            self.assertEqual(calls, [(['cargo', 'update', '-w', '--offline'], copy_root)])
            self.assertIn('version = "99.0.0"', (copy_root / 'crates/mw-cli/Cargo.toml').read_text(encoding='utf-8'))
            self.assertIn('version = "99.0.0"', (copy_root / 'src-tauri/Cargo.toml').read_text(encoding='utf-8'))
            self.assertIn('"version": "99.0.0"', (copy_root / 'package.json').read_text(encoding='utf-8'))
            self.assertTrue((copy_root / 'docs/releases/99.0.0.md').is_file())
            self.assertIn('## [99.0.0]', (copy_root / 'CHANGELOG.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
