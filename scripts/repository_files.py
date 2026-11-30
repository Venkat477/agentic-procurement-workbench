"""Explicit shareable-file inventory; local state never enters the review export."""
from pathlib import Path
import re

ROOT_FILES = {'README.md', 'AGENTS.md', 'CONTRIBUTING.md', 'SECURITY.md', 'LICENSE',
              'Makefile', 'pyproject.toml', 'package.json', 'package-lock.json', '.gitignore', '.env.example'}
ROOT_DIRS = {'.github', 'src', 'web', 'data', 'docs', 'tests', 'scripts', 'skills'}
LOCAL_DIRS = {'.git', '.data', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache',
              '.ruff_cache', '.aws', '.ssh', 'artifacts', 'dist', 'build', 'coverage', 'htmlcov'}
LOCAL_SUFFIXES = {'.pyc', '.pyo', '.log', '.db', '.sqlite', '.sqlite3', '.pem', '.key'}
SECRET_PATTERNS = {
    'private key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'provider token': re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}'),
    'GitHub token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})'),
    'AWS access key': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
}


def local_only(path):
    return (any(part in LOCAL_DIRS or part.endswith('.egg-info') for part in path.parts)
            or path.name == '.DS_Store' or path.suffix in LOCAL_SUFFIXES
            or path.name.endswith('.credentials.json') or path.name.startswith('.credential-')
            or any(suffix in path.name for suffix in ('.sqlite-', '.sqlite3-', '.db-'))
            or (path.name.startswith('.env') and path.name != '.env.example'))


def repository_files(root):
    """Return sorted relative files without following symlinks or copying state."""
    root = Path(root).resolve()
    files = []
    def visit(path):
        relative = path.relative_to(root)
        if local_only(relative):
            return
        if path.is_symlink():
            raise ValueError(f'Review export refuses symlinks: {relative}')
        if path.is_dir():
            for child in sorted(path.iterdir()):
                visit(child)
        elif path.is_file():
            files.append(relative)
    for entry in sorted(root.iterdir()):
        if entry.name in ROOT_FILES or entry.name in ROOT_DIRS:
            visit(entry)
    return files


def secret_findings(root, paths):
    """Conservative known-token checks, not a complete secret/PII detector."""
    findings = []
    for path in paths:
        content = (Path(root) / path).read_bytes()
        if b'\0' in content:
            continue
        text = content.decode('utf-8', errors='replace')
        for line, value in enumerate(text.splitlines(), start=1):
            for label, pattern in SECRET_PATTERNS.items():
                if pattern.search(value):
                    findings.append(f'{path}:{line}: possible {label}')
    return findings
