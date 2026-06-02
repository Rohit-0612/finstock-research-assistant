"""One-shot corpus ingestion.

Reads every PDF in `data/knowledge/`, chunks it, embeds once with
`BAAI/bge-small-en-v1.5`, and persists to:
    * `data/chroma_db/`             — Chroma vector store (dense retrieval)
    * `data/chroma_db/bm25.pkl`     — pickled chunks list for BM25 (sparse)

Runs as `python -m src.rag.ingest`. Safe to re-run — it deletes the old
Chroma collection first so the corpus matches what's on disk.

Lightweight on M2 Air:
    * bge-small (33M params, ~130MB) — explicitly chosen for size.
    * Embeddings happen once at ingest, never at query time.
    * `device='cpu'` is the default; no CUDA stubs loaded.
"""
from __future__ import annotations

import logging
import pickle
import shutil
import sys
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.config import SETTINGS

log = logging.getLogger(__name__)

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
COLLECTION_NAME = "finstock_kb"
CHUNK_SIZE = 800        # chars — roughly 400 tokens for bge-small's 512-tok context
CHUNK_OVERLAP = 100
BM25_PATH = SETTINGS.chroma_dir / "bm25.pkl"


def build_embeddings() -> HuggingFaceEmbeddings:
    """Singleton embeddings instance. Loaded lazily so a missing torch install
    doesn't break unrelated imports."""
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def load_documents() -> list:
    """Load every PDF and markdown/text doc in the knowledge directory.

    PDFs (SEBI investor-education) are the production corpus; markdown is
    supported so the starter primer ships in-repo and the eval works without
    a PDF download step.
    """
    paths = (
        sorted(SETTINGS.knowledge_dir.glob("*.pdf"))
        + sorted(SETTINGS.knowledge_dir.glob("*.md"))
        + sorted(SETTINGS.knowledge_dir.glob("*.txt"))
    )
    if not paths:
        log.warning("No knowledge files found in %s.", SETTINGS.knowledge_dir)
        return []

    docs = []
    for path in paths:
        try:
            loader = PyPDFLoader(str(path)) if path.suffix.lower() == ".pdf" else TextLoader(str(path))
            loaded = loader.load()
            for d in loaded:
                d.metadata["source"] = path.name
            docs.extend(loaded)
            log.info("Loaded %d pages from %s", len(loaded), path.name)
        except Exception as e:
            log.error("Failed to load %s: %s", path.name, e)
    return docs


def chunk(docs: list) -> list:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_documents(docs)


def persist_chroma(chunks: list, embeddings) -> None:
    # Wipe existing collection so re-ingest matches disk state.
    chroma_path = SETTINGS.chroma_dir
    if chroma_path.exists() and any(chroma_path.iterdir()):
        log.info("Clearing existing Chroma store at %s", chroma_path)
        shutil.rmtree(chroma_path)
        chroma_path.mkdir(parents=True, exist_ok=True)

    Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=COLLECTION_NAME,
        persist_directory=str(chroma_path),
    )
    log.info("Persisted %d chunks to Chroma (%s)", len(chunks), chroma_path)


def persist_bm25_corpus(chunks: list) -> None:
    """Pickle the chunk list so the retriever can build a BM25 index without
    re-loading PDFs at startup."""
    serializable = [{"page_content": c.page_content, "metadata": c.metadata} for c in chunks]
    with BM25_PATH.open("wb") as f:
        pickle.dump(serializable, f)
    log.info("Persisted %d chunks for BM25 (%s)", len(chunks), BM25_PATH)


def main() -> int:
    logging.basicConfig(level=SETTINGS.log_level)
    docs = load_documents()
    if not docs:
        print(
            f"No PDFs in {SETTINGS.knowledge_dir}. Drop SEBI investor-education PDFs there "
            "and re-run `python -m src.rag.ingest`.",
            file=sys.stderr,
        )
        return 1
    chunks = chunk(docs)
    log.info("Chunked %d docs -> %d chunks", len(docs), len(chunks))
    embeddings = build_embeddings()
    persist_chroma(chunks, embeddings)
    persist_bm25_corpus(chunks)
    print(f"Ingest complete: {len(chunks)} chunks indexed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
