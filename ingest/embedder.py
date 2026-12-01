"""STAGE 3 — EMBEDDING: chunk JSONL -> persisted ChromaDB collection.

Idempotent: upsert by deterministic chunk id, so re-running never duplicates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from ingest.chunker import Chunk
from ingest.config import (
    CHUNKS_DIR,
    MANIFEST_PATH,
    Settings,
    load_settings,
)

BATCH_SIZE = 128


def load_chunks(chunks_dir: Path = CHUNKS_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(chunks_dir.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            chunks.append(
                Chunk(
                    id=row["id"],
                    doc_id=row["doc_id"],
                    text=row["text"],
                    header=row["header"],
                    chunk_type=row["chunk_type"],
                    section=row["section"],
                    field=row["field"],
                    metadata=row["metadata"],
                )
            )
    return chunks


_CLIENTS: dict[str, object] = {}
_COLLECTIONS: dict[tuple[str, str], object] = {}


def get_client(settings: Settings):
    import chromadb

    key = str(settings.chroma_dir)
    client = _CLIENTS.get(key)
    if client is None:
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=key)
        _CLIENTS[key] = client
    return client


def get_collection(settings: Settings):
    key = (str(settings.chroma_dir), settings.collection)
    collection = _COLLECTIONS.get(key)
    if collection is None:
        collection = get_client(settings).get_or_create_collection(
            name=settings.collection,
            metadata={"hnsw:space": "cosine"},
        )
        _COLLECTIONS[key] = collection
    return collection


def warm_query_model(settings: Settings) -> None:
    """Load Chroma's query embedding model before the first real request."""
    get_collection(settings).query(query_texts=["warmup"], n_results=1)


def build_index(settings: Settings, *, rebuild: bool = False) -> dict:
    from sentence_transformers import SentenceTransformer

    chunks = load_chunks()
    if not chunks:
        raise RuntimeError("no chunks found; run `python -m ingest.pipeline --stage chunk`")

    client = get_client(settings)
    if rebuild:
        try:
            client.delete_collection(settings.collection)
        except Exception:  # noqa: BLE001 - collection may not exist yet
            pass
    collection = client.get_or_create_collection(
        name=settings.collection,
        metadata={"hnsw:space": "cosine"},
    )

    model = SentenceTransformer(settings.embedding_model)
    dim = model.get_sentence_embedding_dimension()

    texts = [c.embed_text() for c in chunks]
    embeddings = model.encode(
        texts,
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        collection.upsert(
            ids=[c.id for c in batch],
            embeddings=embeddings[start : start + BATCH_SIZE].tolist(),
            documents=[c.text for c in batch],
            metadatas=[c.metadata for c in batch],
        )

    ids_hash = hashlib.sha256("\n".join(sorted(c.id for c in chunks)).encode()).hexdigest()
    manifest = {
        "model": settings.embedding_model,
        "dim": dim,
        "count": collection.count(),
        "snapshot": settings.snapshot.isoformat(),
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "chunk_hashes": ids_hash,
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"  indexed {collection.count()} chunks (dim={dim}, model={settings.embedding_model})")
    return manifest


def check_staleness(settings: Settings) -> str | None:
    """Return a warning string when the index does not match the corpus."""
    if not MANIFEST_PATH.exists():
        return "STALE_INDEX: no index manifest; run `--stage embed`"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("snapshot") != settings.snapshot.isoformat():
        return (
            "STALE_INDEX: manifest snapshot "
            f"{manifest.get('snapshot')} != corpus snapshot {settings.snapshot.isoformat()}"
        )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Embed chunks into ChromaDB")
    parser.add_argument("--rebuild", action="store_true", help="drop and rebuild the collection")
    args = parser.parse_args(argv)
    settings = load_settings()
    build_index(settings, rebuild=args.rebuild)
    return 0


if __name__ == "__main__":
    sys.exit(main())
