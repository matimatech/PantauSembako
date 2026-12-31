# PantauSembako Sulsel

Sistem pemantauan harga bahan pokok harian *end-to-end* untuk membantu pemilik warung makan, katering, dan UMKM kuliner di **Sulawesi Selatan** mengambil keputusan belanja lebih cepat dan hemat.

## Masalah yang Diselesaikan

Pemilik UMKM kuliner sering baru sadar margin tergerus setelah harga bahan pokok melonjak beberapa hari berturut-turut, atau tidak menyadari selisih harga pasar tradisional dan pedagang besar (grosir) sedang melebar. **PantauSembako** menggabungkan dua sumber resmi pemerintah ke satu pipeline analitik, web dashboard ramah HP, dan bot Telegram interaktif.

## Cakupan Data

- **5 Komoditas Pokok:** Cabai Rawit Merah, Bawang Merah, Telur Ayam Ras, Beras Medium, Minyak Goreng Curah.
- **2 Sumber Resmi:**
  - **PIHPS Bank Indonesia** (Sulawesi Selatan, Pasar Tradisional & Pedagang Besar/Grosir).
  - **SP2KP Kementerian Perdagangan** (Rata-rata eceran Provinsi Sulawesi Selatan).

## Arsitektur Sistem

```mermaid
flowchart LR
    A[PIHPS BI & SP2KP API] --> B[Ingestion Python + httpx]
    B --> C[Transform & Cleaner]
    C --> D[(PostgreSQL 16)]
    D --> E[SQL Analytics Views & Price Alerts]
    E --> F[Web Dashboard FastAPI]
    E --> G[Telegram Bot Notifier & Polling]
```

## Fitur Utama

- **Pipeline ETL Idempoten:** Mengambil data harian lintas sumber secara terisolasi, membersihkan format angka/tanggal, lalu melakukan *upsert* ke PostgreSQL.
- **Analitik Berbasis SQL View:** Menghitung perubahan harian, perbandingan terhadap rata-rata 7 hari sebelumnya (`MA7`), deteksi rekor 30 hari, serta selisih hemat kulakan grosir vs pasar tradisional.
- **Peringatan Anti-Spam:** Aturan lonjakan harga (`SPIKE_MA7` & `NEW_30D_HIGH`) dilengkapi *cooldown* 3 hari per komoditas dan pasar.
- **Web Dashboard Responsif:** Katalog kartu per komoditas dengan bahasa sehari-hari, *sparkline* tren harian, sorotan peluang hemat kulakan, dan modal grafik fluktuasi 3 garis interaktif saat kartu diklik.
- **Telegram Bot Interaktif:** Notifikasi otomatis saat lonjakan terdeteksi, ditambah perintah `/harga`, `/hemat`, `/peringatan`, dan `/cek <bahan>`.

## Struktur Proyek

```text
PantauSembako/
├── docker-compose.yml            # PostgreSQL 16 (host port 5433)
├── sql/
│   ├── schema.sql                # Tabel commodities & daily_prices
│   └── analytics_views.sql       # Tabel price_alerts & 2 SQL analytics views
└── src/pantausembako/
    ├── ingestion/                # Penarik data PIHPS BI & SP2KP Kemendag
    ├── transform/                # Pembersih & normalisasi data mentah
    ├── storage/                  # Upsert idempoten ke PostgreSQL
    ├── analytics/                # Mesin evaluasi peringatan + cooldown 3 hari
    ├── web/                      # FastAPI server, query dashboard, & UI statis
    ├── bot/                      # Formatter, pengirim notifikasi, & polling Telegram
    └── pipeline.py               # Entrypoint orkestrasi harian end-to-end
```

## Cara Menjalankan Secara Lokal

### 1. Prasyarat
- Python 3.11+ & [uv](https://docs.astral.sh/uv/)
- Docker Desktop / Docker Engine

### 2. Konfigurasi & Database
```bash
cp .env.example .env
# Isi TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID di .env jika ingin mengaktifkan bot Telegram

docker compose up -d
uv sync
```

### 3. Jalankan Pipeline Harian
```bash
uv run python -m pantausembako.pipeline
```

### 4. Jalankan Web Dashboard
```bash
uv run uvicorn pantausembako.web.app:app --host 0.0.0.0 --port 8000
```
Buka `http://127.0.0.1:8000` di browser (desktop maupun mode layar HP).

### 5. Jalankan Telegram Bot
```bash
uv run python -m pantausembako.bot.polling
```
Uji di Telegram dengan mengirim `/start`, `/harga`, `/hemat`, `/peringatan`, atau `/cek cabai`.

## Pipeline Harian di GitHub Actions

Workflow `.github/workflows/daily-pipeline.yml` berjalan 2x sehari (10:17 & 16:17 WITA) dan terbagi dua job:

1. **`pihps`** — `runs-on: self-hosted`. Mengambil data PIHPS dari `bi.go.id`. WAF bi.go.id memblokir IP datacenter GitHub (Azure) dari path `/hargapangan/*` (mengembalikan halaman HTML statis, bukan JSON), terbukti via workflow `PIHPS Diagnostic`. Maka job ini harus berjalan dari **self-hosted runner di koneksi IP residensial** (bukan datacenter). Output mentah diunggah sebagai artifact.
2. **`etl`** — `runs-on: ubuntu-latest`. Mengunduh artifact PIHPS, mengambil SP2KP dari `kemendag.go.id` (tidak diblokir), lalu transform → upsert PostgreSQL → evaluasi alert → Telegram.

### Setup self-hosted runner (sekali)
1. Di repo GitHub: **Settings → Actions → Runners → New self-hosted runner** (Linux).
2. Jalankan perintah config & `./run.sh` di mesin rumah/VPS yang selalu menyala dan terhubung internet residensial (bukan cloud datacenter). Mesin ini akan menjalankan job `pihps` sesuai jadwal.
3. Runner self-hosted menerima secret repo yang sama (`DATABASE_URL`, `TELEGRAM_*`) seperti runner hosted, janya job `etl` tetap memakainya.

Jika runner self-hosted offline saat jadwal, job `pihps` tertahan antrian dan job `etl` ikut menunggu (karena `needs: pihps`) — batalkan run yang macet di tab Actions lalu jalankan ulang via **workflow_dispatch** setelah runner online. Jika job `pihps` *gagal cepat* (mis. PIHPS error transien), `if: always()` membuat `etl` tetap berjalan dengan data SP2KP saja (artifact PIHPS diunduh dengan `continue-on-error`).

---

Diracik untuk UMKM Sulawesi Selatan oleh **Afrizal** ([matimatech/PantauSembako](https://github.com/matimatech/PantauSembako)).
