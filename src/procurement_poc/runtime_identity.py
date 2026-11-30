"""Process build identity and single-process checkpoint mutation ownership."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from threading import Lock


def source_build_id() -> str:
    root = Path(__file__).resolve().parents[2]
    paths = [*sorted((root / "src" / "procurement_poc").rglob("*.py")),
             *sorted(path for path in (root / "web").glob('*') if path.suffix in {'.html', '.js', '.css'}),
             root / "pyproject.toml"]
    digest = sha256()
    for path in paths:
        if not path.is_file():
            continue  # Installed packages need not include the web app or project file.
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


# Captured once: an old process must not report the hash of subsequently edited files.
BUILD_ID = source_build_id()
_active_runs: set[tuple[str, str]] = set()
_lock = Lock()


@contextmanager
def exclusive_run(checkpoint_path: str, run_id: str):
    """Reject competing resumes instead of queuing an old approval for the next gate.

    The local HTTP server is one process. Distributed workers require an external
    lease/transaction and are deliberately outside this guard's guarantee.
    """
    key = (str(Path(checkpoint_path).resolve()), run_id)
    with _lock:
        if key in _active_runs:
            raise ValueError("This workflow is already running. Wait for its current action to finish.")
        _active_runs.add(key)
    try:
        yield
    finally:
        with _lock:
            _active_runs.discard(key)
