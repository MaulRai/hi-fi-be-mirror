<div align="center">

# ⚙️ HIFI BE: Chatbot & Semantic Search


[![pipeline status](https://gitlab.cs.ui.ac.id/ppl-fasilkom-ui/2026/kelas-d/hi-fi/hi-fi-be/badges/main/pipeline.svg)](https://gitlab.cs.ui.ac.id/ppl-fasilkom-ui/2026/kelas-d/hi-fi/hi-fi-be/-/pipelines)
[![coverage report](https://gitlab.cs.ui.ac.id/ppl-fasilkom-ui/2026/kelas-d/hi-fi/hi-fi-be/badges/main/coverage.svg)](https://gitlab.cs.ui.ac.id/ppl-fasilkom-ui/2026/kelas-d/hi-fi/hi-fi-be/-/pipelines)

**The Intelligent Backend Engine for Information at Fasilkom UI.**

[Deskripsi](#-deskripsi) • [Fitur Utama](#-fitur-utama) • [Anggota Tim](#-anggota-tim) • [Panduan Pengembangan](#-panduan-pengembangan)

</div>

---

## 📝 Deskripsi

**HIFI BE** adalah engine backend yang menyediakan layanan **Chatbot Cerdas** dan **Pencarian Semantik** untuk ekosistem website [cs.ui.ac.id](https://cs.ui.ac.id).

Dibangun menggunakan FastAPI, repositori ini menangani logika pemrosesan pencarian, pengambilan informasi berbasis graph/vektor, dan manajemen data untuk mendukung pengalaman pencarian yang kontekstual.

## ✨ Fitur Utama

- 🧠 **Semantic Search API**: Endpoint untuk pencarian berbasis makna menggunakan embedding dan vector database.
- 💬 **Intelligent Chatbot Engine**: Layanan backend yang memproses percakapan seputar akademik dan fasilitas Fasilkom UI.
- 🚀 **High Performance**: Arsitektur asinkronus menggunakan FastAPI untuk responsivitas maksimal.

## 👥 Anggota Tim

Proyek ini dikembangkan oleh Kelompok D - PPL Fasilkom UI 2026:

| NPM | Nama | Peran |
| :--- | :--- | :--- |
| **2306152102** | Janssen Benedict | Developer |
| **2306216636** | Muhammad Raihan Maulana | Project Manager / Developer |
| **2306275084** | Wisnu Nugroho | Developer |
| **2306152222** | Ivan Jehuda Angi | Developer |
| **2306274951** | Gilbert Kristian | Developer |
| **2306274996** | Favian Zhafif Rizqullah Permana | Developer |
| **2306202826** | Nobel Julian Bintang | Scrum Master / Developer |
| **2306241764** | Figo Favian Ragazo | Developer |

---

## 🛠️ Panduan Pengembangan

### Instalasi & Menjalankan Lokal
Pastikan Anda menggunakan **Python 3.11+**.

```bash
# Clone repository
git clone https://gitlab.cs.ui.ac.id/ppl-fasilkom-ui/2026/kelas-d/hi-fi/hi-fi-be.git

# Masuk ke direktori
cd hi-fi-be

# Buat virtual environment
python -m venv .venv
source .venv/bin/activate  # Untuk Windows: .venv\Scripts\activate

# Install dependensi
pip install -r requirements.txt

# Jalankan server development
fastapi dev main.py
```

### Kualitas Kode & Testing
Kami menjaga standar kualitas tinggi melalui pengujian otomatis dan linting:

- **Unit Testing**: `pytest`
- **Coverage Report**: `pytest --cov=.`
- **Linting Check**: `ruff check .`
- **Formatting**: `ruff format .`
- **Type Checking**: `mypy .`
