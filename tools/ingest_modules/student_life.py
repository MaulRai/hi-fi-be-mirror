<<<<<<< HEAD
from .common import pick_tautan, safe_join
=======
# ruff: noqa: E501

from .common import safe_join, pick_tautan
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1


def ingest_kehidupan_kampus(
    json_data, graph, embeddings, page_url="/kemahasiswaan/kehidupan-kampus"
):
    """Ingest konten kehidupan kampus dengan struktur Entity-Based yang baru."""
    data = json_data.get("kehidupan_kampus", {})
    page_tautan = pick_tautan(data, json_data)
    if not data:
        print("  -> Data kehidupan_kampus kosong atau format tidak sesuai.")
        return

    pengantar = data.get("pengantar", "")
    if pengantar:
        text_content_pengantar = f"Pengantar Kehidupan Kampus Fasilkom UI:\n{pengantar}"
        print("  -> Generating embedding untuk Kehidupan Kampus: Pengantar...")
        vector_pengantar = embeddings.embed_query(text_content_pengantar)

        cypher_pengantar = """
        MERGE (k:KehidupanKampusItem {nama: 'Pengantar Kehidupan Kampus'})
        SET k.kategori = 'Pengantar',
            k.deskripsi = $deskripsi,
            k.tautan = $tautan,
            k.page_url = $page_url,
            k.text_content = $text_content,
            k.embedding = $embedding
        """
        graph.query(
            cypher_pengantar,
            params={
                "deskripsi": pengantar,
                "tautan": page_tautan,
                "page_url": page_url,
                "text_content": text_content_pengantar,
                "embedding": vector_pengantar,
            },
        )

    kategori_mapping = {
        "fasilitas_kampus": "Fasilitas Kampus",
        "organisasi_mahasiswa": "Organisasi Mahasiswa",
        "kegiatan_dan_kepanitiaan": "Kegiatan dan Kepanitiaan",
        "peta_transportasi": "Peta Transportasi",
        "agenda_terdekat": "Agenda Terdekat",
    }

    for json_key, nama_kategori in kategori_mapping.items():
        items = data.get(json_key, [])

        for item in items:
            nama = item.get("nama", "")
            deskripsi = item.get("deskripsi", "")
            tautan = item.get("tautan", "")
            url_gambar = item.get("url_gambar", "")
            jadwal = item.get("jadwal", "")
            lokasi = item.get("lokasi", "")

            parts = [f"Kategori: {nama_kategori}", f"Nama: {nama}"]
            if deskripsi:
                parts.append(f"Deskripsi: {deskripsi}")
            if jadwal:
                parts.append(f"Jadwal: {jadwal}")
            if lokasi:
                parts.append(f"Lokasi: {lokasi}")
            text_content = "\n".join(parts)

            print(f"  -> Generating embedding untuk {nama_kategori}: {nama[:30]}...")
            vector = embeddings.embed_query(text_content)

            cypher = """
            MERGE (k:KehidupanKampusItem {nama: $nama, kategori: $kategori})
            SET k.deskripsi = $deskripsi,
                k.tautan = $tautan,
                k.url_gambar = $url_gambar,
                k.jadwal = $jadwal,
                k.lokasi = $lokasi,
                k.page_url = $page_url,
                k.page_tautan = $page_tautan,
                k.text_content = $text_content,
                k.embedding = $embedding
            """

            graph.query(
                cypher,
                params={
                    "nama": nama,
                    "kategori": nama_kategori,
                    "deskripsi": deskripsi,
                    "tautan": tautan,
                    "url_gambar": url_gambar,
                    "jadwal": jadwal,
                    "lokasi": lokasi,
                    "page_url": page_url,  # Metadata untuk klik di frontend
                    "page_tautan": page_tautan,
                    "text_content": text_content,
                    "embedding": vector,
                },
            )


def ingest_layanan_mahasiswa(json_data, graph, embeddings):
    """Ingest layanan mahasiswa (layanan, denah/virtual tour, peta transportasi)."""
    data = json_data.get("kemahasiswaan", {}).get("layanan_mahasiswa", {})
    section_tautan = pick_tautan(data, json_data)
    section_judul = data.get("judul_seksi", "Layanan Mahasiswa")

    def _upsert_item(item, kategori):
        nama = item.get("nama", "")
        deskripsi = item.get("deskripsi", "") or ""
        tautan = item.get("tautan", "") or ""
        url_gambar = item.get("url_gambar", "") or ""

        text_content = safe_join(
            [
                f"Nama: {nama}",
                f"Kategori: {kategori}",
                f"Deskripsi: {deskripsi}",
                f"Tautan: {tautan}",
                f"Gambar: {url_gambar}",
                f"Seksi: {section_judul}",
            ]
        )

        print(f"  -> Generating embedding untuk Layanan: {nama[:40]} ({kategori})...")
        vector = embeddings.embed_query(text_content)

        cypher = """
        MERGE (l:LayananMahasiswaItem {nama: $nama, kategori: $kategori})
        SET l.deskripsi = $deskripsi,
            l.tautan = $tautan,
            l.url_gambar = $url_gambar,
            l.section_judul = $section_judul,
            l.section_tautan = $section_tautan,
            l.text_content = $text_content,
            l.embedding = $embedding
        """

        graph.query(
            cypher,
            params={
                "nama": nama,
                "kategori": kategori,
                "deskripsi": deskripsi,
                "tautan": tautan,
                "url_gambar": url_gambar,
                "section_judul": section_judul,
                "section_tautan": section_tautan,
                "text_content": text_content,
                "embedding": vector,
            },
        )

    for item in data.get("daftar_layanan", []):
        _upsert_item(item, kategori="layanan")

    for item in data.get("denah_dan_virtual_tour", []):
        _upsert_item(item, kategori="denah_virtual_tour")

    for item in data.get("peta_transportasi", []):
        _upsert_item(item, kategori="peta_transportasi")


def ingest_prestasi_mahasiswa(json_data, graph, embeddings):
    """Ingest prestasi mahasiswa (pengantar, arsip, pelaporan, media)."""
    data = json_data.get("kemahasiswaan", {}).get("prestasi_mahasiswa", {})
    tautan = pick_tautan(data, json_data)

    pengantar_text = safe_join(data.get("pengantar", []))
    quote = data.get("quote", "")
    quote_author = data.get("quote_author", "")
    arsip_meta = data.get("arsip_prestasi", {})
    arsip_judul = arsip_meta.get("judul", "Prestasi Mahasiswa")
    media_urls = (
        data.get("prestasi_mahasiswa_2025", [])
        if isinstance(data.get("prestasi_mahasiswa_2025"), list)
        else []
    )

    pelaporan = data.get("pelaporan_prestasi", {})
    pelaporan_judul = pelaporan.get("judul", "")
    pelaporan_deskripsi = pelaporan.get("deskripsi", "")
    tombol = (
        pelaporan.get("tombol_aksi", {})
        if isinstance(pelaporan.get("tombol_aksi", {}), dict)
        else {}
    )
    tombol_teks = tombol.get("teks", "")
    tombol_tautan = tombol.get("tautan", "")

    text_content_main = safe_join(
        [
            f"Judul: {arsip_judul}",
            f"Pengantar: {pengantar_text}",
            f"Quote: {quote}",
            f"Quote Author: {quote_author}",
            f"Pelaporan: {pelaporan_judul}",
            f"Pelaporan Deskripsi: {pelaporan_deskripsi}",
            f"CTA: {tombol_teks} -> {tombol_tautan}",
            f"Tautan: {tautan}",
        ]
    )

    print(f"  -> Generating embedding untuk Prestasi Mahasiswa: {arsip_judul[:40]}...")
    prestasi_vector = embeddings.embed_query(text_content_main)

    cypher_prestasi = """
    MERGE (p:PrestasiMahasiswa {judul: $judul})
    SET p.pengantar = $pengantar,
        p.quote = $quote,
        p.quote_author = $quote_author,
        p.pelaporan_judul = $pelaporan_judul,
        p.pelaporan_deskripsi = $pelaporan_deskripsi,
        p.tombol_teks = $tombol_teks,
        p.tombol_tautan = $tombol_tautan,
        p.tautan = $tautan,
        p.media_2025 = $media_urls,
        p.text_content = $text_content,
        p.embedding = $embedding
    """
    graph.query(
        cypher_prestasi,
        params={
            "judul": arsip_judul,
            "pengantar": pengantar_text,
            "quote": quote,
            "quote_author": quote_author,
            "pelaporan_judul": pelaporan_judul,
            "pelaporan_deskripsi": pelaporan_deskripsi,
            "tombol_teks": tombol_teks,
            "tombol_tautan": tombol_tautan,
            "tautan": tautan,
            "media_urls": media_urls,
            "text_content": text_content_main,
            "embedding": prestasi_vector,
        },
    )

    for arsip in arsip_meta.get("daftar_tautan", []):
        tahun = arsip.get("tahun", "")
        judul = arsip.get("judul", "")
        tautan = arsip.get("tautan", "")
        text_content_arsip = safe_join(
            [
                f"Judul: {judul}",
                f"Tahun: {tahun}",
                f"Tautan: {tautan}",
            ]
        )
        arsip_vector = embeddings.embed_query(text_content_arsip)

        cypher_arsip = """
        MATCH (p:PrestasiMahasiswa {judul: $parent_judul})
        MERGE (a:ArsipPrestasi {judul: $judul, tahun: $tahun})
        SET a.tautan = $tautan,
            a.text_content = $text_content,
            a.embedding = $embedding
        MERGE (p)-[:MEMILIKI_ARSIP]->(a)
        """
        graph.query(
            cypher_arsip,
            params={
                "parent_judul": arsip_judul,
                "judul": judul,
                "tahun": tahun,
                "tautan": tautan,
                "text_content": text_content_arsip,
                "embedding": arsip_vector,
            },
        )

    if pelaporan_judul or pelaporan_deskripsi or tombol_teks or tombol_tautan:
        text_content_pelaporan = safe_join(
            [
                f"Judul: {pelaporan_judul}",
                f"Deskripsi: {pelaporan_deskripsi}",
                f"CTA: {tombol_teks} -> {tombol_tautan}",
            ]
        )
        pelaporan_vector = embeddings.embed_query(text_content_pelaporan)

        cypher_pelaporan = """
        MATCH (p:PrestasiMahasiswa {judul: $parent_judul})
        MERGE (c:PrestasiPelaporan {judul: $pelaporan_judul})
        SET c.deskripsi = $pelaporan_deskripsi,
            c.tombol_teks = $tombol_teks,
            c.tombol_tautan = $tombol_tautan,
            c.text_content = $text_content,
            c.embedding = $embedding
        MERGE (p)-[:MEMILIKI_PELAPORAN]->(c)
        """
        graph.query(
            cypher_pelaporan,
            params={
                "parent_judul": arsip_judul,
                "pelaporan_judul": pelaporan_judul or "Pelaporan Prestasi",
                "pelaporan_deskripsi": pelaporan_deskripsi,
                "tombol_teks": tombol_teks,
                "tombol_tautan": tombol_tautan,
                "text_content": text_content_pelaporan,
                "embedding": pelaporan_vector,
            },
        )
