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
]
FULLTEXT_INDEX_NAME = "search_fulltext_idx"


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

<<<<<<< HEAD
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
=======
    def vector_search(self, embedding: list[float], 
                      top_k_per_index: int = 3) -> list[RetrievedNode]:
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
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

<<<<<<< HEAD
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
=======
    def keyword_search(self, query_text: str, limit: int = 20) -> list[RetrievedNode]:
        fulltext_query = """
        CALL db.index.fulltext.queryNodes($index_name, $query_text)
        YIELD node, score
        RETURN
            labels(node) AS labels,
            coalesce(node.judul, node.nama, node.bidang, node.pertanyaan, 'Untitled') AS title,
            coalesce(node.tautan, node.tautan_agenda, node.tautan_website, node.tautan_profil, node.tombol_tautan, node.page_url, node.section_tautan, '') AS tautan,
            coalesce(node.text_content, '') AS snippet,
            score AS score
        LIMIT $limit
        """

        fallback_query = """
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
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

<<<<<<< HEAD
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
=======
        try:
            rows = self.connection.run_query(
                fulltext_query,
                {
                    "index_name": FULLTEXT_INDEX_NAME,
                    "query_text": query_text,
                    "limit": limit,
                },
            )
        except Exception:
            rows = self.connection.run_query(fallback_query, {"query_text": query_text, "limit": limit})

>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1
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