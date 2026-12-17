"""Switch active environment (.env + C:\\Users\\Public\\tce_settings.json)."""
import json
import re
import sys
from dotenv import dotenv_values

from config.test_data import ROOT_DIR
from utils.app_launcher import SETTINGS_PATH


def switch_env(target: str) -> None:
    target = target.strip().lower()
    if not re.match(r"^[a-z0-9_-]+$", target):
        raise ValueError(f"Invalid environment name: {target!r}")
    source_env = ROOT_DIR / f".env.{target}"
    active_env = ROOT_DIR / ".env"

    if not source_env.exists():
        available = sorted(p.name.removeprefix(".env.") for p in ROOT_DIR.glob(".env.*") if not p.name.endswith(".example"))
        raise FileNotFoundError(f"Environment file not found: {source_env} (available: {', '.join(available)})")

    env_text = source_env.read_text(encoding="utf-8")
    parsed = dotenv_values(source_env)
    base_url = str(parsed.get("BASE_URL") or "").strip()
    if not base_url:
        raise RuntimeError(f"BASE_URL missing in {source_env}")

    if SETTINGS_PATH.exists():
        raw_settings = SETTINGS_PATH.read_text(encoding="utf-8")
        qa_backup = SETTINGS_PATH.with_name("tce_settings.qa.json")
        if not qa_backup.exists():
            qa_backup.write_text(raw_settings, encoding="utf-8")

        settings = json.loads(raw_settings)
        profiles = settings.get("profiles") or []
        if profiles:
            settings["profiles"] = [profiles[0]]
            settings["profiles"][0]["path"] = base_url
        else:
            settings["profiles"] = [{"name": target, "path": base_url}]
        updated = json.dumps(settings, indent=4)
        SETTINGS_PATH.write_text(updated, encoding="utf-8")
        SETTINGS_PATH.with_name(f"tce_settings.{target}.json").write_text(updated, encoding="utf-8")
        print(f"[OK] Updated {SETTINGS_PATH} -> {base_url}")
    else:
        print(f"[WARN] {SETTINGS_PATH} not found; skipped desktop client settings update.")

    active_env.write_text(env_text, encoding="utf-8")
    print(f"[OK] Switched active .env to {target.upper()} ({base_url})")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python utils/env_switcher.py <qa|ultra|localhost>")
        sys.exit(1)
    switch_env(sys.argv[1])
