"""Local credential resolution; secrets never belong in workflow/model snapshots."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import re
import shlex
import tempfile


class CredentialConfigurationError(RuntimeError):
    code = "model_configuration_required"


class CredentialStore:
    def __init__(self, path: Path | None = None, dotenv_path: Path | None = None):
        self.path = path
        self.dotenv_path = dotenv_path if dotenv_path is not None else Path.cwd() / ".env"

    def _saved(self) -> str:
        if self.path is None or not self.path.exists():
            return ""
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, encoding="utf-8") as stream:
                value = json.load(stream).get("openai_api_key", "")
            if not isinstance(value, str):
                raise ValueError
            return value
        except (OSError, ValueError, AttributeError):
            raise CredentialConfigurationError("The saved OpenAI configuration could not be read. Replace or remove the key in Settings.") from None

    def _dotenv(self, name: str) -> str:
        # Deliberately support literal single-line KEY=value entries only.
        # Never execute shell code or expand variables from a credential file.
        try:
            lines = self.dotenv_path.read_text(encoding="utf-8-sig").splitlines()
        except FileNotFoundError:
            return ""
        except (OSError, UnicodeError):
            raise CredentialConfigurationError("The server could not read .env. Check its permissions or configure a key in Settings.") from None
        value = ""
        for line in lines:
            match = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
            if not match or match[1] != name:
                continue
            raw = match[2].strip()
            try:
                if raw.startswith(('"', "'")):
                    tokens = shlex.split(raw, comments=True, posix=True)
                    if len(tokens) != 1:
                        raise ValueError
                    value = tokens[0]
                else:
                    value = "" if raw.startswith("#") else re.split(r"\s+#", raw, maxsplit=1)[0].strip()
            except ValueError:
                raise CredentialConfigurationError(f"Invalid .env entry for {name}. Use a single-line KEY=value entry.") from None
        return value

    def resolve(self, name: str) -> tuple[str, str]:
        if not name:
            return "", "not_required"
        if name == "OPENAI_API_KEY":
            saved = self._saved()
            if saved:
                return saved, "saved"
        value = os.environ.get(name, "").strip()
        if value:
            return value, "environment"
        value = self._dotenv(name).strip()
        return (value, "dotenv") if value else ("", "missing")

    def status(self, name: str = "OPENAI_API_KEY") -> dict:
        try:
            value, source = self.resolve(name)
            return {"configured": bool(value) or not name, "source": source,
                    "saved": bool(self._saved()) if name == "OPENAI_API_KEY" else False}
        except CredentialConfigurationError:
            return {"configured": False, "source": "unavailable", "saved": bool(self.path and self.path.exists())}

    def save_openai(self, value: str | None) -> None:
        if self.path is None:
            raise ValueError("Credential storage is unavailable.")
        if value is not None:
            if not isinstance(value, str) or not value.strip() or len(value) > 4096:
                raise ValueError("Enter an OpenAI API key, or use Remove saved key.")
            value = value.strip()
            if not value.isascii() or any(char.isspace() or ord(char) < 33 for char in value):
                raise ValueError("An API key must be a single value without whitespace.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".credential-", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump({"openai_api_key": value or ""}, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def require_model(self, config) -> str:
        name = config.api_key_env or ("OPENAI_API_KEY" if config.provider == "openai" else "")
        if config.provider == "openai" and (saved := self._saved()):
            return saved
        # Only the OpenAI provider may consume the UI's saved OpenAI key.
        if name == "OPENAI_API_KEY" and config.provider != "openai":
            value = os.environ.get(name, "").strip() or self._dotenv(name).strip()
        else:
            value, _ = self.resolve(name)
        if name and not value:
            if config.provider == "openai":
                raise CredentialConfigurationError(
                    "OpenAI configuration is required. Add your API key in Settings, "
                    f"or set {name} in the server environment or .env, then retry your request."
                )
            raise CredentialConfigurationError(f"{config.provider} configuration is required. Set {name} in the server environment or .env.")
        return value


_current: ContextVar[CredentialStore | None] = ContextVar("procurement_credentials", default=None)

def current_credentials() -> CredentialStore:
    return _current.get() or CredentialStore()

@contextmanager
def credential_context(store: CredentialStore | None):
    token = _current.set(store)
    try:
        yield
    finally:
        _current.reset(token)
