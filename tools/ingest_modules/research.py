<<<<<<< HEAD
from .common import pick_tautan, safe_join
=======
# ruff: noqa: E501

from .common import safe_join, pick_tautan
>>>>>>> 11c153935b9f1c29d2327c89d6da981c5d6a1df1


def ingest_penelitian(json_data, graph, embeddings):
    """Ingest penelitian (pengantar, laboratorium, agenda penelitian)."""
    data = json_data.get("penelitian_fasilkom", {})
    tautan = pick_tautan(data, json_data)
    pengantar = data.get("pengantar", {})
    judul_pengantar = pengantar.get("judul", "Penelitian Fasilkom UI")
    deskripsi_pengantar = pengantar.get("deskripsi", "")

    text_pengantar = safe_join(
        [
            f"Judul: {judul_pengantar}",
            f"Deskripsi: {deskripsi_pengantar}",
            f"Tautan: {tautan}",
        ]
    )
    print(
        f"  -> Generating embedding untuk Pengantar Penelitian: {judul_pengantar[:40]}..."
    )
    pengantar_vec = embeddings.embed_query(text_pengantar)

    cypher_pengantar = """
    MERGE (p:PenelitianFasilkom {judul: $judul})
    SET p.deskripsi = $deskripsi,
        p.tautan = $tautan,
        p.text_content = $text_content,
        p.embedding = $embedding
    """
    graph.query(
        cypher_pengantar,
        params={
            "judul": judul_pengantar,
            "deskripsi": deskripsi_pengantar,
            "tautan": tautan,
            "text_content": text_pengantar,
            "embedding": pengantar_vec,
        },
    )

    for lab in data.get("laboratorium_penelitian", []):
        nama = lab.get("nama", "")
        kepala = lab.get("kepala_lab", lab.get("kepala_pusat", ""))
        deskripsi = lab.get("deskripsi", "")
        url_gambar = lab.get("url_gambar", "")
        topik = (
            lab.get("topik_penelitian", [])
            if isinstance(lab.get("topik_penelitian"), list)
            else []
        )
        tautan_web = lab.get("tautan_website", "")
        tautan_profil = lab.get("tautan_profil_kepala", "")

        text_lab = safe_join(
            [
                f"Nama: {nama}",
                f"Kepala: {kepala}",
                f"Deskripsi: {deskripsi}",
                f"Topik: {safe_join(topik)}",
                f"Website: {tautan_web}",
                f"Profil: {tautan_profil}",
            ]
        )

        print(f"  -> Generating embedding untuk Lab: {nama[:40]}...")
        lab_vec = embeddings.embed_query(text_lab)

        cypher_lab = """
        MATCH (p:PenelitianFasilkom {judul: $parent_judul})
        MERGE (l:ResearchLab {nama: $nama})
        SET l.kepala = $kepala,
            l.deskripsi = $deskripsi,
            l.url_gambar = $url_gambar,
            l.topik = $topik,
            l.tautan_website = $tautan_web,
            l.tautan_profil = $tautan_profil,
            l.text_content = $text_content,
            l.embedding = $embedding
        MERGE (p)-[:MEMILIKI_LAB_PENELITIAN]->(l)
        """
        graph.query(
            cypher_lab,
            params={
                "parent_judul": judul_pengantar,
                "nama": nama,
                "kepala": kepala,
                "deskripsi": deskripsi,
                "url_gambar": url_gambar,
                "topik": topik,
                "tautan_web": tautan_web,
                "tautan_profil": tautan_profil,
                "text_content": text_lab,
                "embedding": lab_vec,
            },
        )

    for agenda in data.get("agenda_penelitian", []):
        judul_event = agenda.get("judul_event", "")
        tanggal = agenda.get("tanggal", "")
        bulan = agenda.get("bulan", "")
        waktu = agenda.get("waktu", "")
        lokasi = agenda.get("lokasi", "")

        text_agenda = safe_join(
            [
                f"Judul: {judul_event}",
                f"Tanggal: {tanggal} {bulan}",
                f"Waktu: {waktu}",
                f"Lokasi: {lokasi}",
            ]
        )

        print(
            f"  -> Generating embedding untuk Agenda Penelitian: {judul_event[:40]}..."
        )
        agenda_vec = embeddings.embed_query(text_agenda)

        cypher_agenda = """
        MATCH (p:PenelitianFasilkom {judul: $parent_judul})
        MERGE (a:ResearchAgendaEvent {judul: $judul, tanggal: $tanggal, bulan: $bulan})
        SET a.waktu = $waktu,
            a.lokasi = $lokasi,
            a.text_content = $text_content,
            a.embedding = $embedding
        MERGE (p)-[:MEMILIKI_AGENDA_PENELITIAN]->(a)
        """
        graph.query(
            cypher_agenda,
            params={
                "parent_judul": judul_pengantar,
                "judul": judul_event,
                "tanggal": tanggal,
                "bulan": bulan,
                "waktu": waktu,
                "lokasi": lokasi,
                "text_content": text_agenda,
                "embedding": agenda_vec,
            },
        )


def ingest_pakar(json_data, graph, embeddings):
    """Ingest direktori pakar dan bidang kepakaran."""
    data = json_data.get("pakar_fasilkom", {})
    tautan = pick_tautan(data, json_data)
    judul = data.get("judul", "Pakar Fasilkom UI")
    deskripsi = data.get("deskripsi", "")
    subjudul = data.get("subjudul", "")

    text_dir = safe_join(
        [
            f"Judul: {judul}",
            f"Deskripsi: {deskripsi}",
            f"Subjudul: {subjudul}",
            f"Tautan: {tautan}",
        ]
    )
    print(f"  -> Generating embedding untuk Direktori Pakar: {judul[:40]}...")
    dir_vec = embeddings.embed_query(text_dir)

    cypher_dir = """
    MERGE (d:PakarDirectory {judul: $judul})
    SET d.deskripsi = $deskripsi,
        d.subjudul = $subjudul,
        d.tautan = $tautan,
        d.text_content = $text_content,
        d.embedding = $embedding
    """
    graph.query(
        cypher_dir,
        params={
            "judul": judul,
            "deskripsi": deskripsi,
            "subjudul": subjudul,
            "tautan": tautan,
            "text_content": text_dir,
            "embedding": dir_vec,
        },
    )

    for kp in data.get("daftar_kepakaran", []):
        bidang = kp.get("bidang", "")
        tautan = kp.get("tautan", "")
        text_kp = safe_join([f"Bidang: {bidang}", f"Tautan: {tautan}"])
        kp_vec = embeddings.embed_query(text_kp)

        cypher_kp = """
        MATCH (d:PakarDirectory {judul: $judul})
        MERGE (k:PakarKepakaran {bidang: $bidang})
        SET k.tautan = $tautan,
            k.text_content = $text_content,
            k.embedding = $embedding
        MERGE (d)-[:MEMILIKI_KEPAKARAN]->(k)
        """
        graph.query(
            cypher_kp,
            params={
                "judul": judul,
                "bidang": bidang,
                "tautan": tautan,
                "text_content": text_kp,
                "embedding": kp_vec,
            },
        )
