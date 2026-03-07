from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_community.graphs import Neo4jGraph
from langchain_huggingface import HuggingFaceEmbeddings

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

print("Menghubungkan ke Neo4j (RAG adapter graph)...")
graph = Neo4jGraph(
    url=NEO4J_URI,
    username=NEO4J_USERNAME,
    password=NEO4J_PASSWORD,
    database="8318ff14",
)

print("Memuat Embedding Model (Lokal) untuk ChatChunk...")
embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)


def _build_chunk_id(link: str, chunk: str) -> str:
    # Include source link in hash so same text in different pages can coexist.
    digest = hashlib.sha1(f"{link}||{chunk}".encode("utf-8"), usedforsecurity=False)
    return digest.hexdigest()


def _normalize_tags(raw_tags: Any) -> list[str]:
    if not isinstance(raw_tags, list):
        return []

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_tags:
        if not isinstance(item, str):
            continue

        tag = item.strip()
        if not tag:
            continue

        dedupe_key = tag.lower()
        if dedupe_key in seen:
            continue

        seen.add(dedupe_key)
        cleaned.append(tag)

    return cleaned


def ingest_chat_chunk(record: dict[str, Any]) -> bool:
    link = str(record.get("link", "")).strip()
    chunk = str(record.get("chunk", "")).strip()
    tags = _normalize_tags(record.get("tags", []))

    if not link or not chunk:
        return False

    chunk_id = _build_chunk_id(link=link, chunk=chunk)
    embedding = embeddings.embed_query(chunk)

    query = """
    MERGE (s:ChatSource {link: $link})
      ON CREATE SET s.created_at = timestamp()
      SET s.updated_at = timestamp()

    MERGE (c:ChatChunk {chunk_id: $chunk_id})
      ON CREATE SET c.created_at = timestamp()
      SET c.chunk = $chunk,
          c.link = $link,
          c.embedding = $embedding,
          c.updated_at = timestamp()

    MERGE (c)-[:FROM_SOURCE]->(s)

    WITH c, $tags AS tags
    UNWIND tags AS raw_tag
    WITH c, trim(raw_tag) AS tag_name
    WHERE tag_name <> ''
    MERGE (t:ChatTag {name: toLower(tag_name)})
      ON CREATE SET t.display_name = tag_name, t.created_at = timestamp()
      SET t.updated_at = timestamp()
    MERGE (c)-[:HAS_TAG]->(t)
    """

    graph.query(
        query,
        {
            "link": link,
            "chunk_id": chunk_id,
            "chunk": chunk,
            "embedding": embedding,
            "tags": tags,
        },
    )
    return True


def create_chatbot_indexes() -> None:
    index_queries = [
        """
        CREATE CONSTRAINT chat_source_link_unique IF NOT EXISTS
        FOR (s:ChatSource) REQUIRE s.link IS UNIQUE
        """,
        """
        CREATE CONSTRAINT chat_chunk_id_unique IF NOT EXISTS
        FOR (c:ChatChunk) REQUIRE c.chunk_id IS UNIQUE
        """,
        """
        CREATE CONSTRAINT chat_tag_name_unique IF NOT EXISTS
        FOR (t:ChatTag) REQUIRE t.name IS UNIQUE
        """,
        """
        CREATE VECTOR INDEX chat_chunk_embedding_idx IF NOT EXISTS
        FOR (c:ChatChunk) ON (c.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE FULLTEXT INDEX chat_chunk_text_idx IF NOT EXISTS
        FOR (c:ChatChunk) ON EACH [c.chunk]
        """,
        """
        CREATE FULLTEXT INDEX chat_tag_text_idx IF NOT EXISTS
        FOR (t:ChatTag) ON EACH [t.display_name, t.name]
        """,
    ]

    for query in index_queries:
        graph.query(query)


def load_chunk_records(file_path: Path) -> list[dict[str, Any]]:
    with file_path.open("r", encoding="utf-8") as fp:
        payload = json.load(fp)

    if not isinstance(payload, list):
        raise ValueError("Format JSON tidak valid. Diharapkan list of objects.")

    records: list[dict[str, Any]] = []
    for item in payload:
        if isinstance(item, dict):
            records.append(item)

    return records


if __name__ == "__main__":
    script_dir = Path(__file__).resolve().parent
    chunk_file = script_dir.parent / "context" / "chunk" / "all.json"

    print("\n--- Memulai Proses Ingestion Chatbot RAG Adapter ---")
    print(f"Sumber chunk: {chunk_file}")

    if not chunk_file.exists():
        raise FileNotFoundError(f"File context chunk tidak ditemukan: {chunk_file}")

    print("Membangun constraint/index khusus Chat* ...")
    create_chatbot_indexes()

    rows = load_chunk_records(chunk_file)
    upserted = 0
    skipped = 0

    for idx, row in enumerate(rows, start=1):
        ok = ingest_chat_chunk(row)
        if ok:
            upserted += 1
        else:
            skipped += 1

        if idx % 100 == 0:
            print(f"Diproses: {idx} records")

    print("\n✅ Ingestion Chatbot RAG Adapter selesai.")
    print(f"Total records: {len(rows)} | Upserted: {upserted} | Skipped: {skipped}")
