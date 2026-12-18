"""Розподіл довжин фрагментів — для обґрунтування chunk_chars.
    uv run python scripts/chunk_stats.py ../kb-vault 600 900 1200"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent.parent))


import statistics
import sys
from pathlib import Path

from kb.chunker import chunk_note
from kb.vault import read_vault

if __name__ == "__main__":
    vault = Path(sys.argv[1])
    limits = [int(x) for x in sys.argv[2:]] or [600, 900, 1200]
    notes = read_vault(vault)
    secs = [len(c.text) for n in notes for c in chunk_note(n, 10**9)]
    print(f"notes={len(notes)}; sections (no limit): n={len(secs)} min={min(secs)} median={statistics.median(secs)} max={max(secs)}")
    for lim in limits:
        lens = [len(c.text) for n in notes for c in chunk_note(n, lim)]
        print(f"chunk_chars={lim}: chunks={len(lens)} median={statistics.median(lens)} max={max(lens)}")
