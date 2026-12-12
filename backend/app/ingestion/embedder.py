# Turns text into 384-number vectors with the bge-small model via fastembed
# The model is cached inside backend/.cache so Windows temp cleanup never forces a re-download.
import sys
from functools import lru_cache
from pathlib import Path

from app.config import get_settings

CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "fastembed"


@lru_cache(maxsize=1)
def _model():
    # Imported here so the API and unit tests start fast without loading the ONNX runtime.
    from fastembed import TextEmbedding

    print(f"Loading embedding model {get_settings().embedding_model} (first run downloads ~70-130 MB)...", file=sys.stderr)
    return TextEmbedding(model_name=get_settings().embedding_model, cache_dir=str(CACHE_DIR))


def embed_documents(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    # fastembed returns normalized vectors for bge models, so cosine distance in pgvector works properly.
    return [vector.tolist() for vector in _model().embed(texts, batch_size=32)]

def embed_query(text: str) -> list[float]:
    # Embeds one search question with the same model that embedded the chunks.
    return next(iter(_model().query_embed(text))).tolist()

