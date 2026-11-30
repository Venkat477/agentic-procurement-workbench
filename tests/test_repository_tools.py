"""Review packaging must preserve source while excluding local state and secrets."""
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
try:
    from export_review import export
    from repository_files import repository_files
    from check_repository import broken_links
finally:
    sys.path.pop(0)


class RepositoryToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='review-export-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'source'
        self.root.mkdir()

    def write(self, path, content='fixture'):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def test_export_preserves_source_and_excludes_local_state_even_inside_maintained_directories(self):
        for path in ['README.md', 'src/example.py', 'tests/fixtures/replay.json', '.env.example', '.github/workflows/check.yml']:
            self.write(path)
        private = ['.env', '.data/checkpoints.sqlite3', '.venv/lib/private.py', 'src/nested/.env.local',
                   'docs/key.pem', 'data/local.sqlite3-wal', 'src/__pycache__/cached.pyc', '.git/config',
                   'artifacts/older/source.py', '.DS_Store', 'src/test.credentials.json', 'docs/.credential-pending']
        for path in private: self.write(path, 'private-local-value')
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        target = Path(self.temp.name) / 'agentic-procurement-workbench'
        files, archive = export(self.root, target)
        self.assertEqual(len(files), 5)
        with zipfile.ZipFile(archive) as bundle:
            self.assertEqual(set(bundle.namelist()), {str(Path(target.name) / p) for p in files})
            self.assertTrue(all(b'private-local-value' not in bundle.read(name) for name in bundle.namelist()))
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        with self.assertRaisesRegex(ValueError, 'already exists'): export(self.root, target)
        self.assertTrue((target / 'README.md').is_file())

    def test_export_refuses_symlinks_without_following_them_or_creating_destination(self):
        secret = Path(self.temp.name) / 'private.txt'; secret.write_text('private')
        (self.root / 'src').mkdir()
        (self.root / 'src' / 'leak.py').symlink_to(secret)
        target = Path(self.temp.name) / 'review'
        with self.assertRaisesRegex(ValueError, 'symlink'): export(self.root, target)
        self.assertFalse(target.exists())

    def test_known_credential_signature_stops_export_and_diagnostics_do_not_echo_the_value(self):
        token = 'sk-' + 'x' * 40
        self.write('src/config.py', 'key = ' + repr(token))
        target = Path(self.temp.name) / 'review'
        with self.assertRaises(ValueError) as error: export(self.root, target)
        self.assertIn('src/config.py:1', str(error.exception))
        self.assertNotIn(token, str(error.exception))
        self.assertFalse(target.exists())

    def test_markdown_check_detects_missing_and_nonportable_links_but_skips_external_urls_and_code(self):
        self.write('docs/setup.md', '# Setup')
        self.write('README.md', '[Setup](docs/setup.md#setup) [Missing](docs/missing.md) [External](https://example.org) [Outside](../private.txt)\n```sh\n[example](not-a-link)\n```')
        issues = broken_links(self.root, repository_files(self.root))
        self.assertEqual(len(issues), 2)
        self.assertTrue(any('missing.md' in issue for issue in issues))
        self.assertTrue(any('../private.txt' in issue for issue in issues))
