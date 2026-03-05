# ruff: noqa: E501


def ingest_agenda_fakultas(json_data, graph, embeddings):
    """Memproses JSON agenda fakultas menjadi node AgendaEvent dan relasi lokasi."""
    agenda_list = json_data.get("agenda_fakultas", [])
    for item in agenda_list:
        judul = item.get("judul_event", "")
        tanggal = item.get("tanggal", "")
        bulan = item.get("bulan", "")
        waktu = item.get("waktu", "")
        lokasi = item.get("lokasi", "")
        tautan_agenda = item.get("tautan_agenda", "")
        tautan_gambar = item.get("tautan_gambar", "")

        text_content = (
            f"Agenda: {judul}\nTanggal: {tanggal} {bulan}\nWaktu: {waktu}\n"
            f"Lokasi: {lokasi}\nTautan: {tautan_agenda}"
        )

        print(f"  -> Generating embedding untuk Agenda: {judul[:40]}...")
        vector = embeddings.embed_query(text_content)

        cypher = """
        MERGE (e:AgendaEvent {judul: $judul, tanggal: $tanggal, bulan: $bulan})
        SET e.waktu = $waktu,
            e.lokasi = $lokasi,
            e.tautan = $tautan_agenda,
            e.tautan_agenda = $tautan_agenda,
            e.tautan_gambar = $tautan_gambar,
            e.text_content = $text_content,
            e.embedding = $embedding
        FOREACH (_ IN CASE WHEN $lokasi IS NOT NULL AND $lokasi <> '' THEN [1] ELSE [] END |
            MERGE (l:Lokasi {nama: $lokasi})
            MERGE (e)-[:BERLOKASI_DI]->(l)
        )
        RETURN e
        """

        graph.query(
            cypher,
            params={
                "judul": judul,
                "tanggal": tanggal,
                "bulan": bulan,
                "waktu": waktu,
                "lokasi": lokasi,
                "tautan_agenda": tautan_agenda,
                "tautan_gambar": tautan_gambar,
                "text_content": text_content,
                "embedding": vector,
            },
        )


def ingest_staff_timeline(json_data, graph, embeddings):
    """Memproses JSON staff timeline menjadi node StaffTimelineEvent dan relasi lokasi."""
    timeline_list = json_data.get("staff-timeline", [])
    for item in timeline_list:
        judul = item.get("judul_event", "")
        tanggal = item.get("tanggal", "")
        bulan = item.get("bulan", "")
        waktu = item.get("waktu", "")
        lokasi = item.get("lokasi", "")
        tautan = item.get("tautan_staff_timeline", "")
        tautan_gambar = item.get("tautan_gambar", "")

        text_content = (
            f"Staff Timeline: {judul}\nTanggal: {tanggal} {bulan}\nWaktu: {waktu}\n"
            f"Lokasi: {lokasi}\nTautan: {tautan}"
        )

        print(f"  -> Generating embedding untuk Staff Timeline: {judul[:40]}...")
        vector = embeddings.embed_query(text_content)

        cypher = """
        MERGE (e:StaffTimelineEvent {judul: $judul, tanggal: $tanggal, bulan: $bulan})
        SET e.waktu = $waktu,
            e.lokasi = $lokasi,
            e.tautan = $tautan,
            e.tautan_gambar = $tautan_gambar,
            e.text_content = $text_content,
            e.embedding = $embedding
        FOREACH (_ IN CASE WHEN $lokasi IS NOT NULL AND $lokasi <> '' THEN [1] ELSE [] END |
            MERGE (l:Lokasi {nama: $lokasi})
            MERGE (e)-[:BERLOKASI_DI]->(l)
        )
        RETURN e
        """

        graph.query(
            cypher,
            params={
                "judul": judul,
                "tanggal": tanggal,
                "bulan": bulan,
                "waktu": waktu,
                "lokasi": lokasi,
                "tautan": tautan,
                "tautan_gambar": tautan_gambar,
                "text_content": text_content,
                "embedding": vector,
            },
        )
