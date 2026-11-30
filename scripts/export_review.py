"""Create a clean, named review directory and ZIP without local runtime data."""
import argparse
from pathlib import Path
import shutil
import zipfile

from repository_files import ROOT_DIRS, repository_files, secret_findings

ROOT = Path(__file__).resolve().parents[1]
PROJECT_NAME = 'agentic-procurement-workbench'


def export(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output == root or output in root.parents:
        raise ValueError('Export destination must not replace the source tree or its parent.')
    archive = output.with_suffix('.zip')
    if output.exists() or archive.exists():
        raise ValueError('Export destination already exists; choose a new path rather than overwriting review files.')
    files = repository_files(root)
    if not files:
        raise ValueError('No shareable project files were found.')
    if output.is_relative_to(root) and output.parts[len(root.parts)] in ROOT_DIRS:
        raise ValueError('Export must be outside maintained source directories (use artifacts/ or an external directory).')
    findings = secret_findings(root, files)
    if findings:
        raise ValueError('\n'.join(findings))
    output.mkdir(parents=True)
    for relative in files:
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / relative, destination)
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
        for relative in files:
            bundle.write(output / relative, arcname=Path(output.name) / relative)
    return files, archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts' / PROJECT_NAME)
    args = parser.parse_args()
    files, archive = export(ROOT, args.output)
    print(f'Created {args.output.resolve()} ({len(files)} files)')
    print(f'Created {archive}')
    print('Excluded local databases, credentials, environments, caches and Git history. Review content before publishing.')


if __name__ == '__main__':
    main()
