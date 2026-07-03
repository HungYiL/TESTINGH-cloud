#!/usr/bin/env python3
"""Test Grok Enterprise API key for English Notebook."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app  # noqa: F401  # loads .env
from grok_client import GrokConfigError, GrokCreditsError, grok_complete

KEY_NAME_FILE = ROOT / "grok_key_name.txt"
EXPECTED_NAME = KEY_NAME_FILE.read_text(encoding="utf-8").strip() if KEY_NAME_FILE.exists() else ""


def main() -> int:
    print("English Notebook — Grok API check")
    auth_mode = os.environ.get("GROK_AUTH", "oauth")
    print(f"Auth mode: {auth_mode}")
    if EXPECTED_NAME:
        print(f"Console key name (if using api_key): {EXPECTED_NAME}")
    try:
        from grok_client import load_oauth_token
        _, team = load_oauth_token()
        print(f"OAuth team: {team}")
    except Exception:
        pass
    try:
        reply = grok_complete("Reply with exactly: ok", max_tokens=10, temperature=0)
        print(f"OK — Grok replied: {reply.strip()!r}")
        return 0
    except GrokCreditsError as exc:
        print(f"FAIL — {exc}")
        print("\nNext steps:")
        print("1. Open Grok API Key Settings (Supermicro enterprise login)")
        print(f"2. Create/rename key: {EXPECTED_NAME or 'smci-xai-dev-mkt-hungyiliu-english-coach-01'}")
        print("3. Paste the new xai-... secret into .env as XAI_API_KEY")
        print("4. Ask IT to assign API credits/licenses if you still get 403")
        return 1
    except GrokConfigError as exc:
        print(f"FAIL — {exc}")
        return 1
    except Exception as exc:
        print(f"FAIL — {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())