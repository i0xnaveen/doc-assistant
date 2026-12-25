"""Read and merge-write the .env file without disturbing anything the user already customised."""
import os
from pathlib import Path

from dotenv import dotenv_values


def read_env(path: Path) -> dict[str, str]:
    """Existing values, with keys upper-cased (settings are case-insensitive, so `jwt_secret` == `JWT_SECRET`)."""
    if not path.exists():
        return {}
    return {k.upper(): v for k, v in dotenv_values(path).items() if v is not None}


def _format(value: str) -> str:
    if not value:
        return ""
    if all(ch.isalnum() or ch in "-_./:@,+=" for ch in value):
        return value
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def write_env(path: Path, pairs: dict[str, str]) -> None:
    """Update the given keys in place (matching case-insensitively), append the rest, keep every other line."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out, done = [], set()
    for line in lines:
        s = line.strip()
        key = s.split("=", 1)[0].strip().upper() if s and not s.startswith("#") and "=" in s else None
        if key in pairs:
            if key not in done:  # first occurrence is rewritten, accidental duplicates are dropped
                out.append(f"{key}={_format(pairs[key])}")
                done.add(key)
            continue
        out.append(line)
    new = [k for k in pairs if k not in done]
    if new:
        if out and out[-1].strip():
            out.append("")
        out.append("# --- written by `make setup` ---")
        out += [f"{k}={_format(pairs[k])}" for k in new]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)  # it holds API keys: readable by you only
