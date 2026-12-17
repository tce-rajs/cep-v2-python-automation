"""Simple central Test Data helper for the Python CEP v2 suite."""
from pathlib import Path
import re
from urllib.parse import urlparse
from dotenv import dotenv_values
import os

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
ASSETS_DIR = ROOT_DIR / "fixtures" / "assets"


def read_dotenv(env_path: Path = ENV_PATH) -> dict[str, str]:
    if not env_path.exists():
        return {}
    return {k: (v or "") for k, v in dotenv_values(env_path).items()}


def get_env(key: str, required: bool = True) -> str:
    parsed = read_dotenv()
    # Check .env first so Windows built-in USERNAME never overrides teacher USERNAME.
    value = parsed.get(key) or os.environ.get(key, "")
    value = str(value).strip()
    if required and not value:
        raise RuntimeError(f'ENVIRONMENT: "{key}" is missing in .env.')
    return value


def get_env_name() -> str:
    explicit = get_env("TEST_ENV", required=False).lower()
    base_url = get_env("BASE_URL", required=False).lower()
    if not base_url:
        raise RuntimeError("ENVIRONMENT: BASE_URL is required in .env.")

    parsed_url = urlparse(base_url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise RuntimeError("ENVIRONMENT: BASE_URL must be an absolute HTTP(S) URL for QA, Ultra, or Localhost.")
    hostname = (parsed_url.hostname or "").lower()
    if hostname == "172.18.2.85":
        resolved = "ultra"
    elif hostname == "ce-qa-school.devstudi.com":
        resolved = "qa"
    elif hostname in ("localhost", "127.0.0.1"):
        resolved = "localhost"
    else:
        raise RuntimeError(f"ENVIRONMENT: Unsupported BASE_URL host: {hostname}")

    if explicit and explicit != resolved:
        raise RuntimeError(f'ENVIRONMENT: TEST_ENV "{explicit}" does not match BASE_URL ({resolved}).')
    return resolved


def get_credentials() -> dict[str, str]:
    return {
        "env_name": get_env_name(),
        "base_url": get_env("BASE_URL"),
        "pin": get_env("VALID_PIN"),
        "pin2": get_env("VALID_PIN_2", required=False),
        "plan_pin": get_env("PLAN_PIN", required=False),
        "invalid_pin": get_env("INVALID_PIN", required=False) or "11111",
        "school": get_env("SCHOOL_NAME", required=False) or "Velammal School",
        "school_search": get_env("SCHOOL_SEARCH_TERM", required=False) or "Velammal",
        "username": get_env("USERNAME", required=False),
        "password": get_env("PASSWORD", required=False),
    }


def get_asset_path(file_name: str) -> str:
    full_path = ASSETS_DIR / file_name
    if not full_path.exists():
        raise FileNotFoundError(f"DATA MISSING: Test asset not found at {full_path}")
    return str(full_path)


TEST_DATA = {
    "wrong_pin": "11111",
    "unknown_user_id": "qa.nonexistent.9999",
    "unknown_password": "TestPass123",
    "no_match_search": "zzznomatch",
    "sample_assets": {
        "png": "sample.png",
        "pdf_3page": "sample-3page.pdf",
        "unsupported_txt": "sample-notes.txt",
    },
    "image_quiz": {
        "grade": "",
        "division": "",
        "subject": "",
        "topic": "",
        "quiz_title": "",
    },
}

SECRET_KEYS = (
    "VALID_PIN",
    "VALID_PIN_2",
    "PLAN_PIN",
    "DATA_PIN",
    "PRINCIPAL_PIN",
    "PASSWORD",
    "PRINCIPAL_PASSWORD",
    "DISPOSABLE_PIN",
    "DISPOSABLE_PASSWORD",
)


def redact_secrets(text: str) -> str:
    """Mask configured credentials, tokens, and URL secret parameters before writing evidence or reports."""
    out = str(text or "")
    if not out:
        return ""
    parsed = read_dotenv()
    for key in SECRET_KEYS:
        val = str(parsed.get(key) or os.environ.get(key, "")).strip()
        if len(val) >= 4:
            out = out.replace(val, f"[REDACTED_{key}]")
    out = re.sub(
        r'(^|[?&\s,;])((?:access_token|refresh_token|id_token|token|password|pin|auth|secret|key)=)[^&\s"\'`]+',
        r"\1\2[REDACTED]",
        out,
        flags=re.I,
    )
    out = re.sub(r"\b(Bearer\s+)[A-Za-z0-9._-]+", r"\1[REDACTED]", out, flags=re.I)
    out = re.sub(
        r'("(?:password|pin|access_token|refresh_token|authorization)"\s*:\s*)"[^"]*"',
        r'\1"[REDACTED]"',
        out,
        flags=re.I,
    )
    return out
