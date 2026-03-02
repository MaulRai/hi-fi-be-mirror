# ruff: noqa: E501

from .common import pick_tautan


def ingest_berita(json_data, graph, embeddings):
    """Memproses JSON Berita menjadi Node Berita, Author, Kategori, dan Relasinya."""
    berita = json_data.get("berita", {})
    judul = berita.get("judul", "")
    author = berita.get("author", "Unknown")
    kategori = berita.get("kategori", "Uncategorized")
    tautan = pick_tautan(berita, json_data)
    tanggal = f"{berita.get('tanggal', '')} {berita.get('bulan', '')}"
    gambar_list = (
        berita.get("gambar", []) if isinstance(berita.get("gambar", []), list) else []
    )

    paragraf_list = berita.get("paragraf_konten", [])
    full_text = (
        f"Judul: {judul}\nKategori: {kategori}\nTanggal: {tanggal}\nKonten: "
        + " ".join(paragraf_list)
    )
    if tautan:
        full_text += f"\nTautan: {tautan}"
    if gambar_list:
        full_text += f"\nGambar: {'; '.join(gambar_list)}"

    print(f"  -> Generating embedding untuk Berita: {judul[:30]}...")
    vector = embeddings.embed_query(full_text)

    cypher = """
    MERGE (b:Berita {judul: $judul})
    SET b.tanggal = $tanggal,
        b.kategori = $kategori,
        b.tautan = $tautan,
        b.text_content = $text_content,
        b.gambar = $gambar,
        b.embedding = $embedding

    MERGE (a:Author {nama: $author})
    MERGE (b)-[:DITULIS_OLEH]->(a)

    MERGE (k:Kategori {nama: $kategori})
    MERGE (b)-[:TERMASUK_KATEGORI]->(k)
    """

    graph.query(
        cypher,
        params={
            "judul": judul,
            "tanggal": tanggal,
            "kategori": kategori,
            "tautan": tautan,
            "text_content": full_text,
            "gambar": gambar_list,
            "embedding": vector,
            "author": author,
        },
    )
    print("  -> Berita berhasil disimpan ke Graph!")
