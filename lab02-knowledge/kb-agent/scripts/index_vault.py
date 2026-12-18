"""Інкрементна індексація сховища.   uv run python scripts/index_vault.py [--chunk-chars 900]"""
import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parent.parent))


import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from kb.chunker import DEFAULT_CHUNK_CHARS
from kb.embedder import get_embedder
from kb.indexer import index_vault
from kb.store import get_client, open_collection

if __name__ == "__main__":
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=os.getenv("OBSIDIAN_VAULT", "../kb-vault"))
    ap.add_argument("--chunk-chars", type=int, default=int(os.getenv("CHUNK_CHARS", DEFAULT_CHUNK_CHARS)))
    a = ap.parse_args()
    emb = get_embedder()
    col = open_collection(get_client(), emb)
    print(index_vault(Path(a.vault), col, emb, a.chunk_chars))
