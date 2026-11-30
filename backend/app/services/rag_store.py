import hashlib
import logging
import re
from pathlib import Path
from typing import Any

import chromadb
import numpy as np
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.utils.embedding_functions import register_embedding_function

from app.config import settings

logger = logging.getLogger("jansetu.rag_store")

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_CHROMA_DIR = BACKEND_DIR / "chroma_db"
HISTORY_COLLECTION = "grievance_history"
ACTIVE_COLLECTION = "active_grievances"
_TOKEN_RE = re.compile(r"[a-z0-9]+", re.ASCII)


@register_embedding_function
class LightweightHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Zero-download, <5 MiB signed feature-hashing embedder (avoids ONNX/512 MiB OOM)."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    @staticmethod
    def name() -> str:
        return "jansetu_lightweight_hash_v1"

    def get_config(self) -> dict[str, Any]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "LightweightHashEmbeddingFunction":
        return LightweightHashEmbeddingFunction(dim=int(config.get("dim", 384)))

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> list[str]:
        return ["cosine", "l2", "ip"]

    def _add_feature(self, vec: np.ndarray, feature: str, weight: float) -> None:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % self.dim
        sign = 1.0 if ((h >> 32) & 1) == 0 else -1.0
        vec[idx] += sign * weight

    def __call__(self, input: Documents) -> Embeddings:
        vectors: list[list[float]] = []
        for doc in input:
            vec = np.zeros(self.dim, dtype=np.float32)
            cleaned = " ".join((doc or "").strip().lower().split())
            tokens = _TOKEN_RE.findall(cleaned)

            for tok in tokens:
                self._add_feature(vec, f"w:{tok}", 2.0)
                if len(tok) >= 4:
                    for i in range(len(tok) - 3):
                        self._add_feature(vec, f"c4:{tok[i : i + 4]}", 1.0)

            for i in range(len(tokens) - 1):
                self._add_feature(vec, f"b:{tokens[i]}_{tokens[i + 1]}", 1.5)

            if not tokens and cleaned:
                for i in range(max(1, len(cleaned) - 2)):
                    self._add_feature(vec, f"raw:{cleaned[i : i + 3]}", 1.0)

            norm = float(np.linalg.norm(vec))
            if norm > 0.0:
                vec /= norm
            else:
                vec[0] = 1.0
            vectors.append(vec.tolist())
        return vectors


class RagStore:
    """ChromaDB persistent vector store for historical RAG and duplicate detection."""

    def __init__(self, persist_dir: Path | None = None) -> None:
        self.persist_dir = persist_dir or settings.resolved_chroma_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.embedding_fn = LightweightHashEmbeddingFunction()
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.history_col = self._get_or_create_collection(HISTORY_COLLECTION)
        self.active_col = self._get_or_create_collection(ACTIVE_COLLECTION)

    def _get_or_create_collection(self, name: str):
        try:
            return self.client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"},
                embedding_function=self.embedding_fn,
            )
        except ValueError:
            logger.warning("Recreating Chroma collection '%s' after embedding function change.", name)
            self.client.delete_collection(name)
            return self.client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"},
                embedding_function=self.embedding_fn,
            )

    def index_history_if_empty(self, records: list[dict[str, Any]], force_rebuild: bool = False) -> int:
        """Index historical grievances on boot if collection is empty (Render cold-start guard)."""
        existing = self.history_col.count()
        if existing > 0 and not force_rebuild:
            logger.info("ChromaDB '%s' already has %d documents; skipping rebuild.", HISTORY_COLLECTION, existing)
            return existing

        if force_rebuild and existing > 0:
            self.client.delete_collection(HISTORY_COLLECTION)
            self.history_col = self._get_or_create_collection(HISTORY_COLLECTION)

        valid_records = [r for r in records if r.get("history_id") and r.get("description")]
        if not valid_records:
            logger.warning("No valid historical records to index into ChromaDB.")
            return 0

        batch_size = 200
        for start in range(0, len(valid_records), batch_size):
            batch = valid_records[start : start + batch_size]
            self.history_col.upsert(
                ids=[r["history_id"] for r in batch],
                documents=[r["description"] for r in batch],
                metadatas=[
                    {
                        "history_id": r["history_id"],
                        "category_name": r.get("category_name", ""),
                        "department_id": r.get("department_id", ""),
                        "taluka": r.get("taluka", ""),
                        "resolution_text": r.get("resolution_text", ""),
                        "status": r.get("status", ""),
                        "resolution_hours": float(r.get("resolution_hours") or 0.0),
                    }
                    for r in batch
                ],
            )
        total = self.history_col.count()
        logger.info("Indexed %d historical cases into ChromaDB '%s'.", total, HISTORY_COLLECTION)
        return total

    def query_similar_history(
        self,
        query_text: str,
        top_k: int = 5,
        department_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k similar historical cases with cosine similarity scores."""
        if self.history_col.count() == 0 or not query_text.strip():
            return []

        where_filter = {"department_id": department_id} if department_id else None
        try:
            results = self.history_col.query(
                query_texts=[query_text],
                n_results=min(top_k, self.history_col.count()),
                where=where_filter,
            )
        except Exception:
            results = self.history_col.query(
                query_texts=[query_text],
                n_results=min(top_k, self.history_col.count()),
            )

        ids = (results.get("ids") or [[]])[0]
        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        matches: list[dict[str, Any]] = []
        for idx, doc_id in enumerate(ids):
            meta = metas[idx] if idx < len(metas) else {}
            distance = float(dists[idx]) if idx < len(dists) else 1.0
            similarity = round(max(0.0, min(1.0, 1.0 - distance)), 4)
            matches.append(
                {
                    "history_id": doc_id,
                    "category_name": meta.get("category_name", ""),
                    "department_id": meta.get("department_id", ""),
                    "taluka": meta.get("taluka", ""),
                    "description": docs[idx] if idx < len(docs) else "",
                    "resolution_text": meta.get("resolution_text", ""),
                    "status": meta.get("status", ""),
                    "similarity_score": similarity,
                }
            )
        return matches

    def upsert_active_grievance(
        self,
        ref_id: str,
        text: str,
        department_id: str,
        taluka: str,
        cluster_id: str,
    ) -> None:
        self.active_col.upsert(
            ids=[ref_id],
            documents=[text],
            metadatas=[
                {
                    "ref_id": ref_id,
                    "department_id": department_id,
                    "taluka": taluka,
                    "cluster_id": cluster_id,
                }
            ],
        )

    def find_similar_active(
        self,
        text: str,
        department_id: str,
        taluka: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if self.active_col.count() == 0 or not text.strip():
            return []

        try:
            results = self.active_col.query(
                query_texts=[text],
                n_results=min(top_k, self.active_col.count()),
                where={"$and": [{"department_id": department_id}, {"taluka": taluka}]},
            )
        except Exception:
            return []
        ids = (results.get("ids") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        matches: list[dict[str, Any]] = []
        for idx, ref_id in enumerate(ids):
            meta = metas[idx] if idx < len(metas) else {}
            distance = float(dists[idx]) if idx < len(dists) else 1.0
            similarity = round(max(0.0, min(1.0, 1.0 - distance)), 4)
            matches.append(
                {
                    "ref_id": ref_id,
                    "cluster_id": meta.get("cluster_id", ""),
                    "similarity_score": similarity,
                }
            )
        return matches


_rag_store: RagStore | None = None


def get_rag_store() -> RagStore:
    global _rag_store
    if _rag_store is None:
        _rag_store = RagStore()
    return _rag_store
