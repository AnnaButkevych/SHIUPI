"""    uv run python scripts/check_vault.py ../kb-vault"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent.parent))


import sys
from pathlib import Path

from kb.vaultcheck import check_vault

if __name__ == "__main__":
    probs = check_vault(Path(sys.argv[1] if len(sys.argv) > 1 else "../kb-vault"))
    print("\n".join(probs) if probs else "OK: vault meets the requirements")
    sys.exit(1 if probs else 0)
