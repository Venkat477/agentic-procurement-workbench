"""Check portable Markdown links and known secret signatures in the review inventory."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from repository_files import repository_files, secret_findings

ROOT = Path(__file__).resolve().parents[1]


def broken_links(root, paths):
    problems = []
    for path in paths:
        if path.suffix != '.md':
            continue
        text = (root / path).read_text()
        text = re.sub(r'```.*?```', '', text, flags=re.S)
        for match in re.finditer(r'\[[^\]]*\]\(([^)]+)\)', text):
            target = match.group(1).strip().strip('<>')
            if urlsplit(target).scheme or target.startswith('#'):
                continue
            file = unquote(target.split('#', 1)[0])
            destination = (root / path.parent / file).resolve()
            if not destination.is_relative_to(root.resolve()) or not destination.exists():
                problems.append(f'{path}: missing or nonportable link: {target}')
    return problems


def main():
    files = repository_files(ROOT)
    issues = [*secret_findings(ROOT, files), *broken_links(ROOT, files)]
    if issues:
        raise SystemExit('\n'.join(issues))
    print(f'Repository checks passed: {len(files)} shareable files, local Markdown links, known secret signatures.')
    print('This is not a complete credential, personal-data, license or security audit.')


if __name__ == '__main__':
    main()
