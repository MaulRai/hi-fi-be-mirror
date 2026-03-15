# ruff: noqa: E501

from .common import pick_tautan, safe_join


def ingest_program_studi(json_data, graph, embeddings, key_utama="ik"):
    """Memproses JSON Program Studi, Mata Kuliah, dan FAQ."""
    data = json_data.get(key_utama, {})
    prodi_info = data.get("program_studi", {})

    nama_prodi = prodi_info.get("nama", "")
    fakultas = prodi_info.get("fakultas", "")
    tautan = pick_tautan(data, prodi_info, json_data)

    deskripsi = str(prodi_info.get("deskripsi", ""))
    visi = data.get("visi_misi", {}).get("visi", "")
    text_content_prodi = f"Program Studi: {nama_prodi}\nFakultas: {fakultas}\nDeskripsi: {deskripsi}\nVisi: {visi}\nTautan: {tautan}"

    print(f"  -> Generating embedding untuk Prodi: {nama_prodi}...")
    prodi_vector = embeddings.embed_query(text_content_prodi)

    cypher_prodi = """
    MERGE (p:ProgramStudi {nama: $nama})
    SET p.fakultas = $fakultas,
        p.tautan = $tautan,
        p.text_content = $text_content,
        p.embedding = $embedding
    """
    graph.query(
        cypher_prodi,
        params={
            "nama": nama_prodi,
            "fakultas": fakultas,
            "tautan": tautan,
            "text_content": text_content_prodi,
            "embedding": prodi_vector,
        },
    )

    faqs = data.get("faq", [])
    for faq in faqs:
        pertanyaan = faq.get("pertanyaan", "")
        jawaban = faq.get("jawaban", "")
        text_content_faq = f"Tanya: {pertanyaan}\nJawab: {jawaban}"
        faq_vector = embeddings.embed_query(text_content_faq)

        cypher_faq = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (f:FAQ {pertanyaan: $pertanyaan})
        SET f.jawaban = $jawaban,
            f.text_content = $text_content,
            f.embedding = $embedding
        MERGE (p)-[:MEMILIKI_FAQ]->(f)
        """
        graph.query(
            cypher_faq,
            params={
                "nama_prodi": nama_prodi,
                "pertanyaan": pertanyaan,
                "jawaban": jawaban,
                "text_content": text_content_faq,
                "embedding": faq_vector,
            },
        )
    print(f"  -> {len(faqs)} FAQ untuk {nama_prodi} berhasil direlasikan!")


def ingest_beasiswa(json_data, graph, embeddings):
    """Ingest daftar beasiswa (nama, deskripsi, tautan)."""
    for item in json_data.get("beasiswa", []):
        nama = item.get("nama", "")
        deskripsi = item.get("deskripsi", "")
        tautan = item.get("tautan", "")
        text_content = safe_join(
            [f"Nama: {nama}", f"Deskripsi: {deskripsi}", f"Tautan: {tautan}"]
        )
        print(f"  -> Generating embedding untuk Beasiswa: {nama[:40]}...")
        vector = embeddings.embed_query(text_content)

        cypher = """
        MERGE (b:Beasiswa {nama: $nama})
        SET b.deskripsi = $deskripsi,
            b.tautan = $tautan,
            b.text_content = $text_content,
            b.embedding = $embedding
        """
        graph.query(
            cypher,
            params={
                "nama": nama,
                "deskripsi": deskripsi,
                "tautan": tautan,
                "text_content": text_content,
                "embedding": vector,
            },
        )


def ingest_kunjungan_kampus(json_data, graph, embeddings):
    """Ingest informasi kunjungan kampus dan FAQ."""
    data = json_data.get("kunjungan_kampus", {})
    judul = data.get("judul", "")
    tautan = pick_tautan(data, json_data)
    deskripsi = data.get("deskripsi", "")
    jadwal = data.get("jadwal_kunjungan", "")
    keterangan_list = data.get("keterangan_kunjungan", [])
    kontak = data.get("kontak_dan_lokasi", {})
    divisi = kontak.get("divisi", "")
    alamat = kontak.get("alamat", "")
    telepon = kontak.get("telepon", "")
    email = kontak.get("email", "")

    text_content = safe_join(
        [
            f"Judul: {judul}",
            f"Deskripsi: {deskripsi}",
            f"Jadwal: {jadwal}",
            f"Keterangan: {safe_join(keterangan_list)}",
            f"Divisi: {divisi}",
            f"Alamat: {alamat}",
            f"Telepon: {telepon}",
            f"Email: {email}",
            f"Tautan: {tautan}",
        ]
    )

    print(f"  -> Generating embedding untuk Kunjungan Kampus: {judul[:40]}...")
    vector = embeddings.embed_query(text_content)

    cypher = """
    MERGE (k:KunjunganKampus {judul: $judul})
    SET k.deskripsi = $deskripsi,
        k.jadwal = $jadwal,
        k.keterangan = $keterangan,
        k.divisi = $divisi,
        k.alamat = $alamat,
        k.telepon = $telepon,
        k.email = $email,
        k.tautan = $tautan,
        k.text_content = $text_content,
        k.embedding = $embedding
    """
    graph.query(
        cypher,
        params={
            "judul": judul,
            "deskripsi": deskripsi,
            "jadwal": jadwal,
            "keterangan": safe_join(keterangan_list),
            "divisi": divisi,
            "alamat": alamat,
            "telepon": telepon,
            "email": email,
            "tautan": tautan,
            "text_content": text_content,
            "embedding": vector,
        },
    )

    for faq in data.get("frequently_asked_questions", []):
        pertanyaan = faq.get("pertanyaan", "")
        jawaban = faq.get("jawaban", "")
        text_content_faq = f"Tanya: {pertanyaan}\nJawab: {jawaban}"
        faq_vector = embeddings.embed_query(text_content_faq)
        cypher_faq = """
        MATCH (k:KunjunganKampus {judul: $judul})
        MERGE (f:FAQ {pertanyaan: $pertanyaan, sumber: $judul})
        SET f.jawaban = $jawaban,
            f.text_content = $text_content,
            f.embedding = $embedding
        MERGE (k)-[:MEMILIKI_FAQ]->(f)
        """
        graph.query(
            cypher_faq,
            params={
                "judul": judul,
                "pertanyaan": pertanyaan,
                "jawaban": jawaban,
                "text_content": text_content_faq,
                "embedding": faq_vector,
            },
        )


def _ingest_sarjana_visi_misi(data, graph, nama):
    visi = data.get("visi_misi", {}).get("visi", "")
    misi_list = data.get("visi_misi", {}).get("misi", [])
    for idx, misi in enumerate(misi_list):
        cypher_misi = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (m:Misi {program: $nama, urutan: $urutan})
        SET m.teks = $misi
        MERGE (p)-[:MEMILIKI_MISI]->(m)
        """
        graph.query(cypher_misi, params={"nama": nama, "urutan": idx, "misi": misi})
    if visi:
        cypher_visi = """
        MATCH (p:ProgramStudi {nama: $nama})
        SET p.visi = $visi
        """
        graph.query(cypher_visi, params={"nama": nama, "visi": visi})


def _ingest_sarjana_profil_cpl(data, graph, nama):
    profil = data.get("profil_lulusan", {})
    for karakter in profil.get("karakteristik", []):
        cypher_kar = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (c:KarakteristikLulusan {program: $nama, teks: $teks})
        MERGE (p)-[:MEMILIKI_KARAKTERISTIK]->(c)
        """
        graph.query(cypher_kar, params={"nama": nama, "teks": karakter})
    for cp in data.get("capaian_pembelajaran", []):
        kode = cp.get("kode", "")
        des = cp.get("deskripsi", "")
        cypher_cp = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (c:CapaianPembelajaran {program: $nama, kode: $kode})
        SET c.deskripsi = $des
        MERGE (p)-[:MEMILIKI_CPL]->(c)
        """
        graph.query(cypher_cp, params={"nama": nama, "kode": kode, "des": des})


def _ingest_sarjana_kurikulum_semester(data, graph, nama):
    for sem in data.get("kurikulum_semester", []):
        semester = sem.get("semester", "")
        for mk in sem.get("mata_kuliah", []):
            mk_nama = (
                mk
                if isinstance(mk, str)
                else mk.get("nama_mata_kuliah") or mk.get("nama") or mk.get("") or mk
            )
            cypher_mk = """
            MATCH (p:ProgramStudi {nama: $nama})
            MERGE (m:MataKuliah {nama: $mk_nama})
            MERGE (p)-[:MENAWARKAN_MK {semester: $semester}]->(m)
            """
            graph.query(
                cypher_mk,
                params={"nama": nama, "mk_nama": mk_nama, "semester": semester},
            )


def _ingest_sarjana_peminatan(data, graph, nama):
    bidang_minat = data.get("bidang_minat", [])
    peminatan = data.get("peminatan", [])
    peminatan_links = data.get("link_peminatan", [])
    if isinstance(peminatan_links, str):
        peminatan_links = [peminatan_links]
    for pm in bidang_minat + peminatan:
        pm_name = pm if isinstance(pm, str) else pm.get("nama")
        if not pm_name:
            continue
        cypher_pm = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (pm:Peminatan {nama: $pm_name})
        MERGE (p)-[:MENAWARKAN_PEMINATAN]->(pm)
        """
        graph.query(cypher_pm, params={"nama": nama, "pm_name": pm_name})
    for link in peminatan_links:
        cypher_pmlink = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (l:PeminatanLink {program: $nama, tautan: $tautan})
        MERGE (p)-[:TAUTAN_PEMINATAN]->(l)
        """
        graph.query(cypher_pmlink, params={"nama": nama, "tautan": link})


def _ingest_sarjana_labs_and_prospek(data, graph, nama):
    for lab in data.get("peminatan_dan_lab", {}).get("daftar_lab", []):
        lab_nama = lab.get("nama_lab", "")
        cypher_lab = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (l:Laboratorium {nama: $lab_nama})
        MERGE (p)-[:MEMILIKI_LAB]->(l)
        """
        graph.query(cypher_lab, params={"nama": nama, "lab_nama": lab_nama})

    for karir in data.get("prospek_karir", []):
        cypher_karir = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (k:ProspekKarir {program: $nama, nama: $karir})
        MERGE (p)-[:MEMILIKI_PROSPEK]->(k)
        """
        graph.query(cypher_karir, params={"nama": nama, "karir": karir})


def _ingest_sarjana_kurikulum_detail(data, graph, nama):
    kur = data.get("kurikulum", {})
    for kg in kur.get("keunggulan", []):
        cypher_kunggul = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (k:Keunggulan {program: $nama, teks: $teks})
        MERGE (p)-[:MEMILIKI_KEUNGGULAN]->(k)
        """
        graph.query(cypher_kunggul, params={"nama": nama, "teks": kg})
    for kelompok in kur.get("mata_kuliah_wajib", []):
        group = kelompok.get("kelompok", "")
        for mk in kelompok.get("daftar", []):
            mk_nama = mk.get("nama", "") if isinstance(mk, dict) else mk
            sks = mk.get("sks", "") if isinstance(mk, dict) else ""
            cypher_mk_w = """
            MATCH (p:ProgramStudi {nama: $nama})
            MERGE (m:MataKuliah {nama: $mk_nama})
            SET m.sks = $sks
            MERGE (p)-[:MENAWARKAN_MK {kelompok: $group, tipe: 'wajib'}]->(m)
            """
            graph.query(
                cypher_mk_w,
                params={"nama": nama, "mk_nama": mk_nama, "sks": sks, "group": group},
            )
    for mkp in kur.get("mata_kuliah_pilihan", []):
        mk_nama = mkp.get("nama", "") if isinstance(mkp, dict) else mkp
        cypher_mk_p = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (m:MataKuliah {nama: $mk_nama})
        MERGE (p)-[:MENAWARKAN_MK {tipe: 'pilihan'}]->(m)
        """
        graph.query(cypher_mk_p, params={"nama": nama, "mk_nama": mk_nama})


def _ingest_sarjana_penerimaan(data, graph, nama):
    penerimaan = data.get("penerimaan_mahasiswa", {})
    for jalur in penerimaan.get("jalur_masuk", {}).get("jalur_tes", []):
        cypher_jalur = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (j:JalurMasuk {program: $nama, nama: $jalur})
        MERGE (p)-[:MEMILIKI_JALUR_MASUK]->(j)
        """
        graph.query(cypher_jalur, params={"nama": nama, "jalur": jalur.get("nama", "")})
    for jalur in penerimaan.get("jalur_masuk", {}).get("jalur_tanpa_tes", []):
        cypher_jalur = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (j:JalurMasuk {program: $nama, nama: $jalur})
        MERGE (p)-[:MEMILIKI_JALUR_MASUK]->(j)
        """
        graph.query(cypher_jalur, params={"nama": nama, "jalur": jalur.get("nama", "")})


def _ingest_sarjana_mitra(data, graph, nama):
    for mitra in data.get("mitra_universitas_dan_gelar", []):
        uni = mitra.get("universitas", "")
        negara = mitra.get("negara", "")
        skema = mitra.get("skema_transfer", "")
        gelar_partner = mitra.get("gelar_partner", "")
        cypher_mitra = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (u:MitraUniversitas {nama: $uni})
        SET u.negara = $negara,
            u.skema_transfer = $skema,
            u.gelar_partner = $gelar_partner
        MERGE (p)-[:BERMITRA_DENGAN]->(u)
        """
        graph.query(
            cypher_mitra,
            params={
                "nama": nama,
                "uni": uni,
                "negara": negara,
                "skema": skema,
                "gelar_partner": gelar_partner,
            },
        )


def _ingest_sarjana_persyaratan(data, graph, nama):
    persyaratan = data.get("persyaratan_masuk", {})
    for key_req, val in persyaratan.items():
        if isinstance(val, dict):
            for subkey, subval in val.items():
                cypher_req = """
                MATCH (p:ProgramStudi {nama: $nama})
                MERGE (r:Persyaratan {program: $nama, jenis: $jenis, detail: $detail})
                MERGE (p)-[:MENSYARATKAN]->(r)
                """
                graph.query(
                    cypher_req,
                    params={
                        "nama": nama,
                        "jenis": key_req,
                        "detail": f"{subkey}: {subval}",
                    },
                )
        else:
            cypher_req = """
            MATCH (p:ProgramStudi {nama: $nama})
            MERGE (r:Persyaratan {program: $nama, jenis: $jenis, detail: $detail})
            MERGE (p)-[:MENSYARATKAN]->(r)
            """
            graph.query(
                cypher_req, params={"nama": nama, "jenis": key_req, "detail": str(val)}
            )


def _ingest_sarjana_faq_alumni(data, graph, embeddings, nama):
    for faq in data.get("faq", []):
        pertanyaan = faq.get("pertanyaan", "")
        jawaban = faq.get("jawaban", "")
        text_content_faq = f"Tanya: {pertanyaan}\nJawab: {jawaban}"
        faq_vector = embeddings.embed_query(text_content_faq)
        cypher_faq = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (f:FAQ {pertanyaan: $pertanyaan, sumber: $nama_prodi})
        SET f.jawaban = $jawaban,
            f.text_content = $text_content,
            f.embedding = $embedding
        MERGE (p)-[:MEMILIKI_FAQ]->(f)
        """
        graph.query(
            cypher_faq,
            params={
                "nama_prodi": nama,
                "pertanyaan": pertanyaan,
                "jawaban": jawaban,
                "text_content": text_content_faq,
                "embedding": faq_vector,
            },
        )

    for alum in data.get("alumni", []):
        cypher_alum = """
        MATCH (p:ProgramStudi {nama: $nama})
        MERGE (a:AlumniHighlight {program: $nama, teks: $teks})
        MERGE (p)-[:MEMILIKI_ALUMNI]->(a)
        """
        graph.query(cypher_alum, params={"nama": nama, "teks": alum})


def _resolve_pascasarjana_data(json_data, key):
    data = json_data.get(key, json_data) if key else json_data
    prodi = data.get("program_studi", {}) if isinstance(data, dict) else {}
    if not prodi and isinstance(data, dict) and "nama" in data:
        prodi = data
    return data, prodi


def _extract_lama_studi_desc(lama_studi):
    if isinstance(lama_studi, dict):
        return lama_studi.get("deskripsi", "") if lama_studi else ""
    if isinstance(lama_studi, str):
        return lama_studi
    return ""


def _ingest_pascasarjana_faq(data, graph, embeddings, nama):
    faqs = data.get("frequently_asked_questions", [])
    for faq in faqs:
        pertanyaan = faq.get("pertanyaan", "")
        jawaban = faq.get("jawaban", "")
        text_content_faq = f"Tanya: {pertanyaan}\nJawab: {jawaban}"
        faq_vector = embeddings.embed_query(text_content_faq)
        cypher_faq = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (f:FAQ {pertanyaan: $pertanyaan, sumber: $nama_prodi})
        SET f.jawaban = $jawaban,
            f.text_content = $text_content,
            f.embedding = $embedding
        MERGE (p)-[:MEMILIKI_FAQ]->(f)
        """
        graph.query(
            cypher_faq,
            params={
                "nama_prodi": nama,
                "pertanyaan": pertanyaan,
                "jawaban": jawaban,
                "text_content": text_content_faq,
                "embedding": faq_vector,
            },
        )


def _ingest_pascasarjana_fasilitas(prodi, graph, nama):
    fasilitas = prodi.get("fasilitas_riset", {})
    for lab in fasilitas.get("daftar_laboratorium", []):
        lab_nama = lab.get("nama", "")
        lab_tautan = lab.get("tautan", "")
        cypher_lab = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (l:Laboratorium {nama: $lab_nama})
        SET l.tautan = $lab_tautan
        MERGE (p)-[:MEMILIKI_LAB]->(l)
        """
        graph.query(
            cypher_lab,
            params={
                "nama_prodi": nama,
                "lab_nama": lab_nama,
                "lab_tautan": lab_tautan,
            },
        )

    for pusat in fasilitas.get("pusat_penelitian", []):
        pusat_nama = pusat.get("nama", "")
        pusat_tautan = pusat.get("tautan", "")
        cypher_pusat = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (c:PusatPenelitian {nama: $pusat_nama})
        SET c.tautan = $pusat_tautan
        MERGE (p)-[:MEMILIKI_PUSAT_PENELITIAN]->(c)
        """
        graph.query(
            cypher_pusat,
            params={
                "nama_prodi": nama,
                "pusat_nama": pusat_nama,
                "pusat_tautan": pusat_tautan,
            },
        )


def _ingest_pascasarjana_semester(prodi, graph, nama):
    for semester_key in [
        "semester1",
        "semester2",
        "semester3",
        "semester4",
        "semester5",
        "semester6",
    ]:
        semester_data = prodi.get(semester_key, {})
        mk_list = (
            semester_data.get("daftar_mata_kuliah", [])
            if isinstance(semester_data, dict)
            else []
        )
        for mk in mk_list:
            kode = mk.get("kode", "")
            nama_mk = mk.get("nama_mata_kuliah", "")
            sks = mk.get("sks", "")
            cypher_mk = """
            MATCH (p:ProgramStudi {nama: $nama_prodi})
            MERGE (m:MataKuliah {kode: $kode, nama: $nama_mk})
            SET m.sks = $sks
            MERGE (p)-[:MENAWARKAN_MK {semester: $semester}]->(m)
            """
            graph.query(
                cypher_mk,
                params={
                    "nama_prodi": nama,
                    "kode": kode,
                    "nama_mk": nama_mk,
                    "sks": sks,
                    "semester": semester_key,
                },
            )


def _collect_peminatan_sources(prodi):
    peminatan_sources = []
    if "peminatan" in prodi:
        peminatan_sources.append(prodi.get("peminatan", []))
    if "peminatan_kurikulum_2020" in prodi:
        peminatan_sources.append(prodi.get("peminatan_kurikulum_2020", []))
    if "specialization_tracks_kurikulum_2024" in prodi:
        peminatan_sources.append(prodi.get("specialization_tracks_kurikulum_2024", []))
    if "mata_kuliah_peminatan" in prodi:
        peminatan_sources.append(
            prodi.get("mata_kuliah_peminatan", {}).get("peminatan", [])
        )
    if "kekhususan" in prodi:
        peminatan_sources.append(prodi.get("kekhususan", {}).get("peminatan", []))
    return peminatan_sources


def _ingest_pascasarjana_peminatan(prodi, graph, nama):
    for source in _collect_peminatan_sources(prodi):
        for pm in source:
            nama_pm = (
                pm.get("nama")
                or pm.get("nama_peminatan")
                or pm.get("nama_track")
                or pm.get("nama_distribusi")
            )
            tautan_pm = (
                pm.get("tautan")
                or pm.get("tautan_daftar_dosen")
                or pm.get("tautan_formulir_rekomendasi")
            )
            if not nama_pm:
                continue
            cypher_pm = """
            MATCH (p:ProgramStudi {nama: $nama_prodi})
            MERGE (pm:Peminatan {nama: $nama_pm})
            SET pm.tautan = $tautan_pm
            MERGE (p)-[:MENAWARKAN_PEMINATAN]->(pm)
            """
            graph.query(
                cypher_pm,
                params={
                    "nama_prodi": nama,
                    "nama_pm": nama_pm,
                    "tautan_pm": tautan_pm,
                },
            )


def _collect_jadwal_candidates(tanggal_penting):
    if isinstance(tanggal_penting, dict):
        jadwal_candidates = []
        for key_candidate in [
            "jadwal",
            "jadwal2",
            "jadwal3",
            "jadwal",
            "daftar_semester",
        ]:
            val = tanggal_penting.get(key_candidate)
            if val:
                if isinstance(val, list):
                    jadwal_candidates.extend(val)
                else:
                    jadwal_candidates.append(val)
        return jadwal_candidates
    if isinstance(tanggal_penting, list):
        return tanggal_penting
    return []


def _ingest_pascasarjana_jadwal(prodi, graph, nama):
    tanggal_penting = prodi.get("tanggal_penting", prodi.get("jadwal_pendaftaran", {}))
    for jadwal in _collect_jadwal_candidates(tanggal_penting):
        kegiatan = jadwal.get("kegiatan", jadwal.get("gelombang", ""))
        pendaftaran = jadwal.get("pendaftaran", "")
        ujian = jadwal.get("ujian", "")
        pengumuman = jadwal.get("pengumuman", "")
        ujian_komputasi = jadwal.get("ujian_komputasi", "")
        ujian_wawancara = jadwal.get("ujian_wawancara", "")
        cypher_jadwal = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (j:Jadwal {program: $nama_prodi, kegiatan: $kegiatan, pendaftaran: $pendaftaran})
        SET j.ujian = $ujian,
            j.pengumuman = $pengumuman,
            j.ujian_komputasi = $ujian_komputasi,
            j.ujian_wawancara = $ujian_wawancara
        MERGE (p)-[:MEMILIKI_JADWAL]->(j)
        """
        graph.query(
            cypher_jadwal,
            params={
                "nama_prodi": nama,
                "kegiatan": kegiatan,
                "pendaftaran": pendaftaran,
                "ujian": ujian,
                "pengumuman": pengumuman,
                "ujian_komputasi": ujian_komputasi,
                "ujian_wawancara": ujian_wawancara,
            },
        )


def _collect_persyaratan_lists(prodi):
    persyaratan_lists = []
    if isinstance(prodi.get("persyaratan_pendaftaran"), dict):
        persyaratan_lists.append(
            prodi.get("persyaratan_pendaftaran", {}).get("persyaratan", [])
        )
        persyaratan_lists.append(
            prodi.get("persyaratan_pendaftaran", {}).get("dokumen", [])
        )
    elif isinstance(prodi.get("persyaratan_pendaftaran"), list):
        persyaratan_lists.append(prodi.get("persyaratan_pendaftaran", []))
    if "persyaratan_akademik" in prodi:
        persyaratan_lists.append(prodi.get("persyaratan_akademik", []))
    if "kriteria_penerimaan" in prodi:
        persyaratan_lists.append(prodi.get("kriteria_penerimaan", []))
    if "persyaratan_administrasi" in prodi:
        persyaratan_lists.append(
            prodi.get("persyaratan_administrasi", {}).get("dokumen", [])
        )
        persyaratan_lists.append(
            prodi.get("persyaratan_administrasi", {}).get("catatan", [])
        )
    return persyaratan_lists


def _ingest_pascasarjana_persyaratan(prodi, graph, nama):
    for plist in _collect_persyaratan_lists(prodi):
        for item in plist:
            text = (
                item
                if isinstance(item, str)
                else item.get("keterangan", "") or item.get("", "")
            )
            if not text:
                continue
            cypher_persyaratan = """
            MATCH (p:ProgramStudi {nama: $nama_prodi})
            MERGE (s:Persyaratan {program: $nama_prodi, teks: $text})
            MERGE (p)-[:MENSYARATKAN]->(s)
            """
            graph.query(cypher_persyaratan, params={"nama_prodi": nama, "text": text})


def _ingest_pascasarjana_journey(lama_studi, graph, nama):
    if not isinstance(lama_studi, dict):
        return
    for journey in lama_studi.get("student_journey", []):
        ket = journey.get("keterangan", "")
        tautan = journey.get("tautan", "")
        cypher_journey = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (j:Journey {program: $nama_prodi, keterangan: $ket})
        SET j.tautan = $tautan
        MERGE (p)-[:MEMILIKI_JOURNEY]->(j)
        """
        graph.query(
            cypher_journey,
            params={"nama_prodi": nama, "ket": ket, "tautan": tautan},
        )


def _ingest_pascasarjana_dosen_link(prodi, graph, nama):
    calon = prodi.get("calon_dosen_pembimbing", {})
    tautan_daftar = (
        calon.get("tautan_daftar_dosen", [])
        if isinstance(calon.get("tautan_daftar_dosen"), list)
        else [calon.get("tautan_daftar_dosen", "")]
    )
    for link in tautan_daftar:
        if not link:
            continue
        cypher_dosen_link = """
        MATCH (p:ProgramStudi {nama: $nama_prodi})
        MERGE (d:DosenPembimbingLink {program: $nama_prodi, tautan: $tautan})
        MERGE (p)-[:DAFTAR_DOSEN_PEMBIMBING]->(d)
        """
        graph.query(cypher_dosen_link, params={"nama_prodi": nama, "tautan": link})


def ingest_sarjana(json_data, graph, embeddings, key):
    """Ingest program sarjana (ik, ik-kki, ka, si) with program, FAQ, kurikulum, peminatan, mitra, prospek."""
    data = json_data.get(key, {}) if key else json_data
    prodi = data.get("program_studi", {})

    nama = prodi.get("nama", "")
    tautan = pick_tautan(data, prodi, json_data)
    nama_inggris = prodi.get("nama_inggris", "")
    fakultas = prodi.get("fakultas", "")
    universitas = prodi.get("universitas", "")
    gelar = prodi.get("gelar_lulusan", "")
    akreditasi = prodi.get("akreditasi", "") or prodi.get("akreditasi_program", "")
    total_sks = prodi.get("total_sks", "")
    durasi = (
        prodi.get("lama_studi", "")
        or prodi.get("durasi", "")
        or prodi.get("total_durasi", "")
    )
    batas_studi = prodi.get("batas_studi_maksimal", "")
    bahasa_pengantar = prodi.get("bahasa_pengantar", "")
    jenis_program = prodi.get("jenis_program", "")
    deskripsi = prodi.get("deskripsi", "")
    if isinstance(deskripsi, list):
        deskripsi = safe_join(deskripsi)

    text_content = safe_join(
        [
            f"Program Studi: {nama}",
            f"Nama Inggris: {nama_inggris}",
            f"Fakultas: {fakultas}",
            f"Universitas: {universitas}",
            f"Gelar: {gelar}",
            f"Akreditasi: {akreditasi}",
            f"Total SKS: {total_sks}",
            f"Durasi: {durasi}",
            f"Batas Studi: {batas_studi}",
            f"Bahasa: {bahasa_pengantar}",
            f"Jenis Program: {jenis_program}",
            f"Deskripsi: {deskripsi}",
            f"Tautan: {tautan}",
        ]
    )

    print(f"  -> Generating embedding untuk Sarjana: {nama[:40]}...")
    prodi_vector = embeddings.embed_query(text_content)

    cypher_prodi = """
    MERGE (p:ProgramStudi {nama: $nama})
    SET p.nama_inggris = $nama_inggris,
        p.fakultas = $fakultas,
        p.universitas = $universitas,
        p.gelar = $gelar,
        p.akreditasi = $akreditasi,
        p.total_sks = $total_sks,
        p.durasi = $durasi,
        p.batas_studi = $batas_studi,
        p.bahasa_pengantar = $bahasa_pengantar,
        p.jenis_program = $jenis_program,
        p.tautan = $tautan,
        p.text_content = $text_content,
        p.embedding = $embedding,
        p.jenjang = 'Sarjana'
    """
    graph.query(
        cypher_prodi,
        params={
            "nama": nama,
            "nama_inggris": nama_inggris,
            "fakultas": fakultas,
            "universitas": universitas,
            "gelar": gelar,
            "akreditasi": akreditasi,
            "total_sks": total_sks,
            "durasi": durasi,
            "batas_studi": batas_studi,
            "bahasa_pengantar": bahasa_pengantar,
            "jenis_program": jenis_program,
            "tautan": tautan,
            "text_content": text_content,
            "embedding": prodi_vector,
        },
    )

    _ingest_sarjana_visi_misi(data, graph, nama)
    _ingest_sarjana_profil_cpl(data, graph, nama)
    _ingest_sarjana_kurikulum_semester(data, graph, nama)
    _ingest_sarjana_peminatan(data, graph, nama)
    _ingest_sarjana_labs_and_prospek(data, graph, nama)
    _ingest_sarjana_kurikulum_detail(data, graph, nama)
    _ingest_sarjana_penerimaan(data, graph, nama)
    _ingest_sarjana_mitra(data, graph, nama)
    _ingest_sarjana_persyaratan(data, graph, nama)
    _ingest_sarjana_faq_alumni(data, graph, embeddings, nama)


def ingest_pascasarjana(json_data, graph, embeddings, key=None):
    """Ingest program pascasarjana (dik/mik/mti) dengan struktur kaya konten."""
    data, prodi = _resolve_pascasarjana_data(json_data, key)

    nama = prodi.get("nama", "")
    tautan = pick_tautan(data, prodi, json_data)
    deskripsi = prodi.get("deskripsi_umum", prodi.get("deskripsi", ""))
    status_akreditasi = prodi.get("status_akreditasi", "")
    visi = prodi.get("visi_dan_misi", {}).get("visi", "")
    misi_list = prodi.get("visi_dan_misi", {}).get("misi", [])
    misi = safe_join(misi_list)
    lama_studi = prodi.get("lama_studi", {})
    lama_studi_desc = _extract_lama_studi_desc(lama_studi)

    text_content_prodi = safe_join(
        [
            f"Program Studi: {nama}",
            f"Status: {status_akreditasi}",
            f"Deskripsi: {deskripsi}",
            f"Visi: {visi}",
            f"Misi: {misi}",
            f"Lama Studi: {lama_studi_desc}",
            f"Tautan: {tautan}",
        ]
    )

    print(f"  -> Generating embedding untuk Pascasarjana: {nama[:40]}...")
    prodi_vector = embeddings.embed_query(text_content_prodi)

    cypher_prodi = """
    MERGE (p:ProgramStudi {nama: $nama})
    SET p.status_akreditasi = $status_akreditasi,
        p.tautan = $tautan,
        p.text_content = $text_content,
        p.embedding = $embedding,
        p.jenjang = 'Pascasarjana'
    """
    graph.query(
        cypher_prodi,
        params={
            "nama": nama,
            "status_akreditasi": status_akreditasi,
            "tautan": tautan,
            "text_content": text_content_prodi,
            "embedding": prodi_vector,
        },
    )

    _ingest_pascasarjana_faq(data, graph, embeddings, nama)
    _ingest_pascasarjana_fasilitas(prodi, graph, nama)
    _ingest_pascasarjana_semester(prodi, graph, nama)
    _ingest_pascasarjana_peminatan(prodi, graph, nama)
    _ingest_pascasarjana_jadwal(prodi, graph, nama)
    _ingest_pascasarjana_persyaratan(prodi, graph, nama)
    _ingest_pascasarjana_journey(lama_studi, graph, nama)
    _ingest_pascasarjana_dosen_link(prodi, graph, nama)
