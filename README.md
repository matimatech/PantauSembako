# PantauSembako

Sistem pemantauan harga bahan pokok harian *end-to-end* untuk membantu pemilik warung makan, katering, dan UMKM kuliner di **6 provinsi Indonesia** mengambil keputusan belanja lebih cepat dan hemat.

## Masalah yang Diselesaikan

Pemilik UMKM kuliner sering baru sadar margin tergerus setelah harga bahan pokok melonjak beberapa hari berturut-turut, atau tidak menyadari selisih harga pasar tradisional dan pedagang besar (grosir) sedang melebar. **PantauSembako** menggabungkan dua sumber resmi pemerintah ke satu pipeline analitik, web dashboard ramah HP, dan bot Telegram interaktif.

## Cakupan Data

- **9 Komoditas Pokok:** Cabai Rawit Merah, Bawang Merah, Bawang Putih, Telur Ayam Ras, Beras Medium, Minyak Goreng Curah, Daging Sapi, Daging Ayam Ras, Gula Pasir.
- **6 Provinsi Aktif:** Sulawesi Selatan, DKI Jakarta, Jawa Barat, Jawa Tengah, Jawa Timur, Sumatera Utara.
- **2 Sumber Resmi:**
  - **PIHPS Bank Indonesia** (Pasar Tradisional & Pedagang Besar/Grosir per provinsi).
  - **SP2KP Kementerian Perdagangan** (Rata-rata eceran per provinsi).

## Arsitektur Sistem

```mermaid
flowchart LR
    A[PIHPS BI & SP2KP API] --> B[Ingestion Python + httpx]
    B --> C[Transform & Cleaner]
    C --> D[(PostgreSQL 16)]
    D --> E[SQL Analytics Views & Price Alerts]
    E --> F[Web Dashboard FastAPI]
    E --> G[Telegram Bot Notifier & Polling]
    G --> H[NLP Parser bahasa natural]
```

## Fitur Utama

- **Pipeline ETL Idempoten:** Mengambil data harian lintas sumber secara terisolasi, membersihkan format angka/tanggal, lalu melakukan *upsert* ke PostgreSQL.
- **Analitik Berbasis SQL View:** Menghitung perubahan harian, perbandingan terhadap rata-rata 7 hari sebelumnya (`MA7`), deteksi rekor 30 hari, serta selisih hemat kulakan grosir vs pasar tradisional.
- **Peringatan Anti-Spam:** Aturan lonjakan harga (`SPIKE_MA7` & `NEW_30D_HIGH`) dilengkapi *cooldown* 3 hari per komoditas dan pasar.
- **Web Dashboard Responsif:** Katalog kartu per komoditas dengan bahasa sehari-hari, *sparkline* tren harian, sorotan peluang hemat kulakan, dan modal grafik fluktuasi 3 garis interaktif saat kartu diklik.
- **Telegram Bot Interaktif:** Notifikasi otomatis saat lonjakan terdeteksi, perintah slash (`/harga`, `/hemat`, `/peringatan`, `/cek <bahan>`), dan **bahasa natural** lewat NLP parser — user cukup mengetik "harga cabai di sulsel" atau "di mana beras paling murah". Mendukung perbandingan harga lintas provinsi (termurah, termahal, side-by-side).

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
    ├── nlp/                     # Parser bahasa natural (intent + entity extraction)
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
Uji di Telegram dengan slash command (`/start`, `/harga`, `/hemat`, `/peringatan`, `/cek cabai`) atau bahasa natural:
- "harga cabai di sulsel"
- "di mana beras paling murah"
- "bandingkan cabai sulsel vs jakarta"
- "cabai naik berapa"
- "hemat kulakan grosir"

## Pipeline Harian Otomatis (dari Laptop)

Pipeline lengkap (PIHPS + SP2KP + /hemat + alert) berjalan dari **laptop di koneksi residensial**, bukan GitHub Actions. Alasannya: WAF `bi.go.id` dan `api-panelhargav2.badanpangan.go.id` memblokir IP datacenter GitHub (Azure) — keduanya hanya merespons dari IP residensial. SP2KP (`kemendag.go.id`) tidak diblokir.

### Setup Windows Task Scheduler (sekali)
1. Pastikan `uv` & Python 3.11+ terpasang, dan `uv sync` sudah dijalankan di repo ini.
2. Pastikan `.env` berisi `DATABASE_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (sama dengan secret GitHub).
3. Buka **Task Scheduler** → **Create Task**:
   - **General**: Name `PantauSembako`, tick **Run whether user is logged on or not**.
   - **Triggers**: **Daily**, mulai 10:15, repeat every 6 hours for 1 day (atau dua trigger: 10:15 & 16:15 WITA).
   - **Actions**: **Start a program** → `run-daily.bat` di folder repo ini. **Start in**: folder repo.
   - **Conditions**: untick "Start only if computer is on AC power" (biar jalan di laptop battery).
4. Data masuk ke Postgres cloud yang sama dengan GitHub Actions (upsert idempotent, no conflict).

### GitHub Actions sebagai backup
Workflow `.github/workflows/daily-pipeline.yml` tetap jalan 2x sehari di `ubuntu-latest`. Karena PIHPS diblokir dari datacenter, hanya SP2KP + ETL yang berhasil — pipeline exit 1 (partial) ditoleransi (`|| true`) supaya cron tetap hijau. Kalau laptop nyala, data lengkap (PIHPS + SP2KP); kalau laptop mati, minimal SP2KP tetap masuk.

---

Diracik untuk UMKM Indonesia oleh **Afrizal** ([matimatech/PantauSembako](https://github.com/matimatech/PantauSembako)).
