# Cross-encoder reranker (free, local, ONNX via fastembed): reads question + chunk together and re-scores each chunk.
# Slower than vector search but more precise, so it only runs on the few dozen candidates hybrid search returns.
import sys
from functools import lru_cache

from app.ingestion.embedder import CACHE_DIR

RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"  # about 80 MB


@lru_cache(maxsize=1)
def _model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    print(f"Loading reranker {RERANK_MODEL} (first run downloads ~80 MB)...", file=sys.stderr)
    return TextCrossEncoder(model_name=RERANK_MODEL, cache_dir=str(CACHE_DIR))


def rerank(query: str, chunks: list) -> list:
    """Re-sorts chunks (objects with .content and .score) by cross-encoder relevance, best first."""
    if not chunks:
        return chunks
    scores = list(_model().rerank(query, [c.content for c in chunks]))
    for chunk, score in zip(chunks, scores):
        chunk.score = float(score)
    return sorted(chunks, key=lambda c: c.score, reverse=True)