"""Моделі ембедингів. Для документів і запитів задаються різні task_type."""

import hashlib
import math
import os
import re
from typing import Protocol

DEFAULT_MODEL = "gemini-embedding-001"
DEFAULT_DIM = 768


class Embedder(Protocol):
    name: str
    dim: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


class GeminiEmbedder:
    """gemini-embedding-001 через Gemini API (ключ GEMINI_API_KEY у .env)."""

    BATCH = 50

    def __init__(self, model: str | None = None, dim: int | None = None):
        self.model = model or os.getenv("EMBED_MODEL", DEFAULT_MODEL)
        self.dim = int(dim or os.getenv("EMBED_DIM", DEFAULT_DIM))
        self.name = self.model
        self._client = None

    def _client_(self):
        if self._client is None:
            from dotenv import load_dotenv
            from google import genai

            load_dotenv()
            self._client = genai.Client()
        return self._client

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        from google.genai import types

        out: list[list[float]] = []
        for i in range(0, len(texts), self.BATCH):
            resp = self._client_().models.embed_content(
                model=self.model,
                contents=texts[i : i + self.BATCH],
                config=types.EmbedContentConfig(
                    task_type=task_type, output_dimensionality=self.dim
                ),
            )
            # при dim < 3072 вектори не нормалізовані: нормалізуємо самі
            out.extend(_normalize(list(e.values)) for e in resp.embeddings)
        return out

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


class HashEmbedder:
    """Детермінований лексичний ембедер для тестів і демо (без мережі й ключа).

    Мішок слів, хешований у вектор фіксованої довжини. Не семантичний: схожість
    дають лише спільні слова. Використовується лише там, де потрібна
    відтворюваність без API.
    """

    name = "hash-v1"

    def __init__(self, dim: int = 256):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for tok in re.findall(r"\w+", text.lower()):
            h = int.from_bytes(
                hashlib.blake2b(tok.encode(), digest_size=4).digest(), "big"
            )
            v[h % self.dim] += 1.0
        return _normalize(v)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


def get_embedder() -> Embedder:
    return GeminiEmbedder()
