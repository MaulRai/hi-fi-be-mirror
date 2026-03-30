# ruff: noqa: E501

from dataclasses import dataclass

from core.database.neo4j_connection import Neo4jConnection

VECTOR_INDEXES = [
    "berita_vektor",
    "prodi_vektor",
    "faq_vektor",
    "agenda_vektor",
    "staff_timeline_vektor",
    "beasiswa_vektor",
    "kunjungan_kampus_vektor",
    "kemahasiswaan_item_vektor",
    "layanan_mahasiswa_vektor",
    "prestasi_mahasiswa_vektor",
    "arsip_prestasi_vektor",
    "prestasi_pelaporan_vektor",
    "penelitian_fasilkom_vektor",
    "research_lab_vektor",
    "research_agenda_vektor",
    "pakar_directory_vektor",
    "pakar_kepakaran_vektor",
    "layout_page_vektor",
]
FULLTEXT_INDEX_NAME = "search_fulltext_idx"
CHAT_CHUNK_EMBEDDING_INDEX = "chat_chunk_embedding_idx"
CHAT_CHUNK_TEXT_INDEX = "chat_chunk_text_idx"
CHAT_TAG_TEXT_INDEX = "chat_tag_text_idx"


@dataclass
class RetrievedNode:
    title: str
    tautan: str
    snippet: str
    labels: list[str]
    score: float
    matched_by: str


class Neo4jService:
    def __init__(self, connection: Neo4jConnection) -> None:
        self.connection = connection

    def vector_search(
        self,
        embedding: list[float],
        top_k_per_index: int = 3,
        # filter opsional (None = tidak diapply)
        labels: list[str] | None = None,
        min_score: float | None = None,
        source: str | None = None,
        jenjang: str | None = None,
    ) -> list[RetrievedNode]:
        query = """
        CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
        YIELD node, score
        RETURN
            labels(node) AS labels,
            coalesce(node.judul, node.nama, node.bidang, node.pertanyaan, 'Untitled') AS title,
            coalesce(node.tautan, node.tautan_agenda, node.tautan_website, node.tautan_profil, node.tombol_tautan, node.page_url, node.section_tautan, '') AS tautan,
            coalesce(node.text_content, '') AS snippet,
            score AS score
        """

        nodes: list[RetrievedNode] = []
        for index_name in VECTOR_INDEXES:
            rows = self.connection.run_query(
                query,
                {
                    "index_name": index_name,
                    "top_k": top_k_per_index,
                    "embedding": embedding,
                    "labels": labels,
                    "min_score": min_score,
                    "source": source,
                    "jenjang": jenjang,
                },
            )
            for row in rows:
                nodes.append(
                    RetrievedNode(
                        title=row.get("title", "Untitled"),
                        tautan=row.get("tautan", ""),
                        snippet=row.get("snippet", ""),
                        labels=row.get("labels", []),
                        score=float(row.get("score", 0.0)),
                        matched_by="vector",
                    )
                )

        return nodes

    def keyword_search(
        self,
        query_text: str,
        limit: int = 20,
        # filter opsional
        labels: list[str] | None = None,
        min_score: float | None = None,
        source: str | None = None,
        jenjang: str | None = None,
    ) -> list[RetrievedNode]:
        query = """
        MATCH (n)
        WHERE n.text_content IS NOT NULL
          AND toLower(n.text_content) CONTAINS toLower($query_text)
        RETURN
            labels(n) AS labels,
            coalesce(n.judul, n.nama, n.bidang, n.pertanyaan, 'Untitled') AS title,
            coalesce(n.tautan, n.tautan_agenda, n.tautan_website, n.tautan_profil, n.tombol_tautan, n.page_url, n.section_tautan, '') AS tautan,
            coalesce(n.text_content, '') AS snippet,
            0.35 AS score
        LIMIT $limit
        """

        rows = self.connection.run_query(
            query,
            {
                "query_text": query_text,
                "limit": limit,
                "labels": labels,
                "min_score": min_score,
                "source": source,
                "jenjang": jenjang,
            },
        )
        return [
            RetrievedNode(
                title=row.get("title", "Untitled"),
                tautan=row.get("tautan", ""),
                snippet=row.get("snippet", ""),
                labels=row.get("labels", []),
                score=float(row.get("score", 0.35)),
                matched_by="keyword",
            )
            for row in rows
        ]

    def vector_search_chunks(
        self,
        embedding: list[float],
        top_k_per_index: int = 5,
        labels: list[str] | None = None,
        min_score: float | None = None,
        source: str | None = None,
        jenjang: str | None = None,
    ) -> list[RetrievedNode]:
        query = """
        CALL db.index.vector.queryNodes($index_name, $top_k, $embedding)
        YIELD node AS c, score
        OPTIONAL MATCH (c)-[:FROM_SOURCE]->(s:ChatSource)
        OPTIONAL MATCH (c)-[:HAS_TAG]->(t:ChatTag)
        WITH
            c,
            score,
            coalesce(s.link, c.link, '') AS tautan,
            [tag IN collect(DISTINCT coalesce(t.display_name, t.name, '')) WHERE tag <> ''] AS labels
        RETURN
            coalesce(
                head(labels),
                c.title,
                c.heading,
                substring(coalesce(c.chunk, ''), 0, 80),
                'Informasi Fasilkom UI'
            ) AS title,
            tautan AS tautan,
            coalesce(c.chunk, '') AS snippet,
            labels AS labels,
            score AS score
        ORDER BY score DESC
        LIMIT $top_k
        """

        rows = self.connection.run_query(
            query,
            {
                "index_name": CHAT_CHUNK_EMBEDDING_INDEX,
                "top_k": top_k_per_index,
                "embedding": embedding,
                "labels": labels,
                "min_score": min_score,
                "source": source,
                "jenjang": jenjang,
            },
        )

        return [
            RetrievedNode(
                title=row.get("title", "chunk-unknown"),
                tautan=row.get("tautan", ""),
                snippet=row.get("snippet", ""),
                labels=row.get("labels", []),
                score=float(row.get("score", 0.0)),
                matched_by="vector",
            )
            for row in rows
        ]

    def keyword_search_chunks(
        self,
        query_text: str,
        limit: int = 20,
        labels: list[str] | None = None,
        min_score: float | None = None,
        source: str | None = None,
        jenjang: str | None = None,
    ) -> list[RetrievedNode]:
        query = """
        CALL {
            CALL db.index.fulltext.queryNodes($chunk_index, $query_text)
            YIELD node, score
            WITH node, score
            WHERE node:ChatChunk
            RETURN node AS c, score AS rank_score

            UNION

            CALL db.index.fulltext.queryNodes($tag_index, $query_text)
            YIELD node, score
            WITH node, score
            WHERE node:ChatTag
            MATCH (c:ChatChunk)-[:HAS_TAG]->(node)
            RETURN c AS c, score AS rank_score
        }
        WITH c, max(rank_score) AS rank_score
        OPTIONAL MATCH (c)-[:FROM_SOURCE]->(s:ChatSource)
        OPTIONAL MATCH (c)-[:HAS_TAG]->(t:ChatTag)
        WITH
            c,
            rank_score,
            coalesce(s.link, c.link, '') AS tautan,
            [tag IN collect(DISTINCT coalesce(t.display_name, t.name, '')) WHERE tag <> ''] AS labels
        RETURN
            coalesce(
                head(labels),
                c.title,
                c.heading,
                substring(coalesce(c.chunk, ''), 0, 80),
                'Informasi Fasilkom UI'
            ) AS title,
            tautan AS tautan,
            coalesce(c.chunk, '') AS snippet,
            labels AS labels,
            rank_score AS score
        ORDER BY rank_score DESC
        LIMIT $limit
        """

        rows = self.connection.run_query(
            query,
            {
                "chunk_index": CHAT_CHUNK_TEXT_INDEX,
                "tag_index": CHAT_TAG_TEXT_INDEX,
                "query_text": query_text,
                "limit": limit,
                "labels": labels,
                "min_score": min_score,
                "source": source,
                "jenjang": jenjang,
            },
        )

        return [
            RetrievedNode(
                title=row.get("title", "chunk-unknown"),
                tautan=row.get("tautan", ""),
                snippet=row.get("snippet", ""),
                labels=row.get("labels", []),
                score=float(row.get("score", 0.0)),
                matched_by="keyword",
            )
            for row in rows
        ]

    def upsert_layout_node(self, slug: str, title: str, embedding: list[float]) -> None:
        """Create or update a LayoutPage node in Neo4j with its embedding."""
        query = """
        MERGE (n:LayoutPage {slug: $slug})
        SET n.judul = $title,
            n.page_url = '/v1/layout/page/' + $slug,
            n.text_content = $title,
            n.embedding = $embedding
        """
        self.connection.run_query(
            query,
            {
                "slug": slug,
                "title": title,
                "embedding": embedding,
            },
        )
