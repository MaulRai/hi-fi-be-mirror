# ruff: noqa: E501

import json
import os

from dotenv import load_dotenv
from ingest_modules.academics import (
    ingest_beasiswa as _ingest_beasiswa,
)
from ingest_modules.academics import (
    ingest_kunjungan_kampus as _ingest_kunjungan_kampus,
)
from ingest_modules.academics import (
    ingest_pascasarjana as _ingest_pascasarjana,
)
from ingest_modules.academics import (
    ingest_program_studi as _ingest_program_studi,
)
from ingest_modules.academics import (
    ingest_sarjana as _ingest_sarjana,
)
from ingest_modules.agenda import (
    ingest_agenda_fakultas as _ingest_agenda_fakultas,
)
from ingest_modules.agenda import (
    ingest_staff_timeline as _ingest_staff_timeline,
)
from ingest_modules.berita import ingest_berita as _ingest_berita
from ingest_modules.common import safe_join
from ingest_modules.research import (
    ingest_pakar as _ingest_pakar,
)
from ingest_modules.research import (
    ingest_penelitian as _ingest_penelitian,
)
from ingest_modules.student_life import (
    ingest_kehidupan_kampus as _ingest_kehidupan_kampus,
)
from ingest_modules.student_life import (
    ingest_layanan_mahasiswa as _ingest_layanan_mahasiswa,
)
from ingest_modules.student_life import (
    ingest_prestasi_mahasiswa as _ingest_prestasi_mahasiswa,
)
from langchain_community.graphs import Neo4jGraph
from langchain_huggingface import HuggingFaceEmbeddings

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

print("Menghubungkan ke Neo4j...")
graph = Neo4jGraph(
    url=NEO4J_URI, username=NEO4J_USERNAME, password=NEO4J_PASSWORD, database="8318ff14"
)

print("Memuat Embedding Model (Lokal)...")
# Model ini ringan, sangat cepat, dan bagus untuk Semantic Search
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")


def _safe_join(items):
    return safe_join(items)


def ingest_berita(json_data):
    return _ingest_berita(json_data, graph, embeddings)


def ingest_program_studi(json_data, key_utama="ik"):
    return _ingest_program_studi(json_data, graph, embeddings, key_utama=key_utama)


def ingest_agenda_fakultas(json_data):
    return _ingest_agenda_fakultas(json_data, graph, embeddings)


def ingest_staff_timeline(json_data):
    return _ingest_staff_timeline(json_data, graph, embeddings)


def ingest_beasiswa(json_data):
    return _ingest_beasiswa(json_data, graph, embeddings)


def ingest_kunjungan_kampus(json_data):
    return _ingest_kunjungan_kampus(json_data, graph, embeddings)


def ingest_kehidupan_kampus(json_data):
    return _ingest_kehidupan_kampus(json_data, graph, embeddings)


def ingest_layanan_mahasiswa(json_data):
    return _ingest_layanan_mahasiswa(json_data, graph, embeddings)


def ingest_prestasi_mahasiswa(json_data):
    return _ingest_prestasi_mahasiswa(json_data, graph, embeddings)


def ingest_penelitian(json_data):
    return _ingest_penelitian(json_data, graph, embeddings)


def ingest_pakar(json_data):
    return _ingest_pakar(json_data, graph, embeddings)


def ingest_sarjana(json_data, key):
    return _ingest_sarjana(json_data, graph, embeddings, key=key)


def ingest_pascasarjana(json_data, key=None):
    return _ingest_pascasarjana(json_data, graph, embeddings, key=key)


if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    BASE_DIR = os.path.abspath(os.path.join(script_dir, "..", "context"))
    print("\n--- Memulai Proses Ingestion Data RAG ---")
    print(f"Base context directory: {BASE_DIR}")

    if not os.path.exists(BASE_DIR):
        raise FileNotFoundError(f"Context directory tidak ditemukan: {BASE_DIR}")

    # 1. Ingest Berita (Contoh menggunakan file berita/wisuda.json)
    berita_files = [
        f"{BASE_DIR}/berita/wisuda.json",
        f"{BASE_DIR}/berita/open-house.json",
        f"{BASE_DIR}/berita/labmino.json",
        f"{BASE_DIR}/berita/kecerdasan-artifisial.json",
    ]
    for path_berita in berita_files:
        if os.path.exists(path_berita):
            print(f"\nMemproses {path_berita}...")
            with open(path_berita, "r", encoding="utf-8") as f:
                ingest_berita(json.load(f))

    # 2. Ingest Program Studi Sarjana (IK, IK-KKI, KA, SI)
    sarjana_files = [
        (f"{BASE_DIR}/akademik/sarjana/ik.json", "ik"),
        (f"{BASE_DIR}/akademik/sarjana/ik-kki.json", "ik_kki"),
        (f"{BASE_DIR}/akademik/sarjana/ka.json", "ka"),
        (f"{BASE_DIR}/akademik/sarjana/si.json", "si"),
    ]
    for path, key in sarjana_files:
        if os.path.exists(path):
            print(f"\nMemproses {path}...")
            with open(path, "r", encoding="utf-8") as f:
                ingest_sarjana(json.load(f), key=key)

    # 3. Ingest Beasiswa
    path_beasiswa = f"{BASE_DIR}/akademik/beasiswa.json"
    if os.path.exists(path_beasiswa):
        print(f"\nMemproses {path_beasiswa}...")
        with open(path_beasiswa, "r", encoding="utf-8") as f:
            ingest_beasiswa(json.load(f))

    # 4. Ingest Agenda Fakultas
    path_agenda = f"{BASE_DIR}/agenda/agenda-fakultas.json"
    if os.path.exists(path_agenda):
        print(f"\nMemproses {path_agenda}...")
        with open(path_agenda, "r", encoding="utf-8") as f:
            ingest_agenda_fakultas(json.load(f))

    # 5. Ingest Staff Timeline
    path_staff_timeline = f"{BASE_DIR}/agenda/staff-timeline.json"
    if os.path.exists(path_staff_timeline):
        print(f"\nMemproses {path_staff_timeline}...")
        with open(path_staff_timeline, "r", encoding="utf-8") as f:
            ingest_staff_timeline(json.load(f))

    # 6. Ingest Kunjungan Kampus
    path_kunjungan = f"{BASE_DIR}/akademik/kunjungan-kampus.json"
    if os.path.exists(path_kunjungan):
        print(f"\nMemproses {path_kunjungan}...")
        with open(path_kunjungan, "r", encoding="utf-8") as f:
            ingest_kunjungan_kampus(json.load(f))

    # 7. Ingest Kehidupan Kampus
    path_kehidupan = f"{BASE_DIR}/kemahasiswaan/kehidupan-kampus.json"
    if os.path.exists(path_kehidupan):
        print(f"\nMemproses {path_kehidupan}...")
        with open(path_kehidupan, "r", encoding="utf-8") as f:
            ingest_kehidupan_kampus(json.load(f))

    # 8. Ingest Layanan Mahasiswa
    path_layanan = f"{BASE_DIR}/kemahasiswaan/layanan-mahasiswa.json"
    if os.path.exists(path_layanan):
        print(f"\nMemproses {path_layanan}...")
        with open(path_layanan, "r", encoding="utf-8") as f:
            ingest_layanan_mahasiswa(json.load(f))

    # 9. Ingest Prestasi Mahasiswa
    path_prestasi = f"{BASE_DIR}/kemahasiswaan/prestasi-mahasiswa.json"
    if os.path.exists(path_prestasi):
        print(f"\nMemproses {path_prestasi}...")
        with open(path_prestasi, "r", encoding="utf-8") as f:
            ingest_prestasi_mahasiswa(json.load(f))

    # 10. Ingest Penelitian (Lab & Agenda)
    path_penelitian = f"{BASE_DIR}/penelitian/lab.json"
    if os.path.exists(path_penelitian):
        print(f"\nMemproses {path_penelitian}...")
        with open(path_penelitian, "r", encoding="utf-8") as f:
            ingest_penelitian(json.load(f))

    # 11. Ingest Pakar Fasilkom
    path_pakar = f"{BASE_DIR}/penelitian/pakar.json"
    if os.path.exists(path_pakar):
        print(f"\nMemproses {path_pakar}...")
        with open(path_pakar, "r", encoding="utf-8") as f:
            ingest_pakar(json.load(f))

    # 12. Ingest Pascasarjana DIK
    path_dik = f"{BASE_DIR}/akademik/pascasarjana/dik.json"
    if os.path.exists(path_dik):
        print(f"\nMemproses {path_dik}...")
        with open(path_dik, "r", encoding="utf-8") as f:
            ingest_pascasarjana(json.load(f), key=None)

    # 13. Ingest Pascasarjana MIK
    path_mik = f"{BASE_DIR}/akademik/pascasarjana/mik.json"
    if os.path.exists(path_mik):
        print(f"\nMemproses {path_mik}...")
        with open(path_mik, "r", encoding="utf-8") as f:
            ingest_pascasarjana(json.load(f), key="mik")

    # 14. Ingest Pascasarjana MTI
    path_mti = f"{BASE_DIR}/akademik/pascasarjana/mti.json"
    if os.path.exists(path_mti):
        print(f"\nMemproses {path_mti}...")
        with open(path_mti, "r", encoding="utf-8") as f:
            ingest_pascasarjana(json.load(f), key="mti")

    print("\nMembangun Vector Index di Neo4j agar pencarian secepat kilat...")
    index_queries = [
        """
        CREATE VECTOR INDEX berita_vektor IF NOT EXISTS
        FOR (b:Berita) ON (b.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX prodi_vektor IF NOT EXISTS
        FOR (p:ProgramStudi) ON (p.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX faq_vektor IF NOT EXISTS
        FOR (f:FAQ) ON (f.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX agenda_vektor IF NOT EXISTS
        FOR (a:AgendaEvent) ON (a.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX staff_timeline_vektor IF NOT EXISTS
        FOR (s:StaffTimelineEvent) ON (s.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX beasiswa_vektor IF NOT EXISTS
        FOR (b:Beasiswa) ON (b.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX kunjungan_kampus_vektor IF NOT EXISTS
        FOR (k:KunjunganKampus) ON (k.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX kemahasiswaan_item_vektor IF NOT EXISTS
        FOR (k:KemahasiswaanItem) ON (k.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX layanan_mahasiswa_vektor IF NOT EXISTS
        FOR (l:LayananMahasiswaItem) ON (l.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX prestasi_mahasiswa_vektor IF NOT EXISTS
        FOR (p:PrestasiMahasiswa) ON (p.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX arsip_prestasi_vektor IF NOT EXISTS
        FOR (a:ArsipPrestasi) ON (a.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX prestasi_pelaporan_vektor IF NOT EXISTS
        FOR (c:PrestasiPelaporan) ON (c.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX penelitian_fasilkom_vektor IF NOT EXISTS
        FOR (p:PenelitianFasilkom) ON (p.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX research_lab_vektor IF NOT EXISTS
        FOR (l:ResearchLab) ON (l.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX research_agenda_vektor IF NOT EXISTS
        FOR (a:ResearchAgendaEvent) ON (a.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX pakar_directory_vektor IF NOT EXISTS
        FOR (d:PakarDirectory) ON (d.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE VECTOR INDEX pakar_kepakaran_vektor IF NOT EXISTS
        FOR (k:PakarKepakaran) ON (k.embedding)
        OPTIONS {indexConfig: {`vector.dimensions`: 384, `vector.similarity_function`: 'cosine'}}
        """,
        """
        CREATE FULLTEXT INDEX search_fulltext_idx IF NOT EXISTS
        FOR (n:Berita|ProgramStudi|FAQ|AgendaEvent|StaffTimelineEvent|Beasiswa|KunjunganKampus|KemahasiswaanItem|LayananMahasiswaItem|PrestasiMahasiswa|ArsipPrestasi|PrestasiPelaporan|PenelitianFasilkom|ResearchLab|ResearchAgendaEvent|PakarDirectory|PakarKepakaran)
        ON EACH [n.text_content]
        """,
    ]

    # Note: dimensi 384 adalah default untuk model all-MiniLM-L6-v2
    for q in index_queries:
        graph.query(q)

    print("\n✅ Ingestion Selesai! Graph Database Anda siap digunakan untuk Chatbot.")
