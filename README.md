# Telekom Müşteri Kaybı (Churn) Tahmini: PostgreSQL + Makine Öğrenmesi

Veritabanı Yönetim Sistemleri dersi dönem projesi. Hazır bir veri seti PostgreSQL veritabanına aktarılır. Model, verisini SQL sorgusuyla veritabanından çeker; eğitimin metrikleri ve her müşteri için tahminler tekrar veritabanına yazılır. Sonuçlar bir Flask REST API üzerinden sunulur ve Streamlit arayüzü bu API'yi çağırarak gösterir. Proje tamamen Docker ile ayağa kalkar.

## Mimari

```
Tarayıcı (:8501) → Streamlit (ui) ──HTTP/JSON──→ Flask API (api, :5000) ──SQL──→ PostgreSQL 17 (db, :5433)
Postman / Swagger ──────────────────HTTP/JSON──→ Flask API
                                                     │
                       POST /api/train → model_egit.py: veriyi SQL ile çek → eğit → model_runs + predictions'a yaz

İlk kurulum (init, bir kez): schema.sql → tablolar; baslangic.py → load_data.py (CSV → tablolar) → model_egit.py
```

- Streamlit veritabanına doğrudan bağlanmaz; bütün veriyi API'den alır.
- Uçtan uca iş akışı diyagramı: `docs/is_akisi.png` (Mermaid kaynağı: `docs/is_akisi.md`).

## Kullanılan teknolojiler
- PostgreSQL 17 (Docker imajı `postgres:17`)
- Python 3.13, pandas, scikit-learn, SQLAlchemy, psycopg
- Flask 3.1 + flasgger (Swagger arayüzü)
- Streamlit (arayüz), requests (API çağrıları)
- Postman (API testleri)
- Docker ve Docker Compose

Kütüphane sürümleri `requirements.txt` dosyasındadır.

## Veritabanı tasarımı
- **customers**, **accounts**, **services**: müşteri, hesap/sözleşme ve hizmet bilgileri (normalize edilmiş)
- **contract_types**, **payment_methods**, **internet_types**: sözlük (lookup) tabloları
- **model_runs**: her eğitimin metrikleri (accuracy, precision, recall, F1) ve parametreleri (JSONB)
- **predictions**: her eğitimde her müşteri için ayrılma olasılığı ve tahmin (`UNIQUE(run_id, customer_id)`)

Tablolar `schema.sql` dosyasında tanımlıdır.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `schema.sql` | 8 tabloyu ve indeksleri oluşturur |
| `load_data.py` | CSV dosyasını temizleyip tablolara yükler |
| `db.py` | Veritabanı bağlantısı (ortam değişkenlerinden) |
| `veri_hazirlik.py` | 6 tablolu JOIN sorgusu ve ön işleme |
| `model_egit.py` | Lojistik Regresyon ve Random Forest eğitimi, sonuçları veritabanına yazma |
| `jsonb_karsilastirma.py` | İlişkisel ve JSONB yapının karşılaştırması |
| `api.py` | Flask REST API ve Swagger |
| `app.py` | Streamlit arayüzü (API'yi çağırır) |
| `baslangic.py` | Docker'da ilk kurulum: veri yoksa yükler, model yoksa eğitir |
| `Dockerfile`, `docker-compose.yml` | Konteyner tanımları |
| `postman/churn_api.postman_collection.json` | Postman koleksiyonu (9 istek) |
| `data/telco_churn.csv` | Veri seti (7043 satır, 21 sütun) |

## Docker ile kurulum (önerilen)

Gereken tek şey Docker Desktop'tır. Docker kurulumunda `.env` dosyası gerekmez; bağlantı bilgileri `docker-compose.yml` içinde verilir.

```
git clone https://github.com/240404958-star/churn-projesi.git
cd churn-projesi
docker compose up -d --build
```

Compose dört servis başlatır:

| Servis | Konteyner | Görevi | Adres |
|---|---|---|---|
| db | churn_db | PostgreSQL 17; ilk açılışta `schema.sql` ile tabloları kurar | `localhost:5433` |
| init | churn_init | Veritabanı boşsa veriyi yükler ve modelleri eğitir, sonra kapanır (Exited) | - |
| api | churn_api | Flask REST API | http://localhost:5000 |
| ui | churn_ui | Streamlit arayüzü | http://localhost:8501 |

Başlatma sırası: db sağlıklı (healthy) olunca init çalışır; init başarıyla bitince api açılır; ui api'den sonra başlar. İlk kurulumda init'in işi biraz sürer; arayüz API'ye ulaşamadığını söylerse sayfayı yenilemek yeterlidir.

Faydalı komutlar:

```
docker compose ps              # servislerin durumu
docker compose logs init       # ilk kurulum çıktısı (yükleme ve eğitim sonuçları)
docker compose down            # durdur (veri korunur)
docker compose down -v         # durdur ve veritabanını sil (sonraki açılışta sıfırdan kurulur)
```

## API ve Swagger

Swagger arayüzü: http://localhost:5000/apidocs

| Metot ve yol | Açıklama |
|---|---|
| GET `/api/health` | API ve veritabanı bağlantısı kontrolü |
| GET `/api/model-runs` | Tüm eğitimler ve metrikleri |
| GET `/api/stats/contract?model=` | Sözleşme türüne göre gerçek ve tahmin edilen kayıp oranı |
| GET `/api/predictions/top-risk?model=&limit=` | Ayrılma olasılığı en yüksek müşteriler (limit 1-100, varsayılan 10) |
| GET `/api/customers` | Müşteri listesi |
| GET `/api/customers/<id>?model=` | Tek müşterinin bilgileri ve tahmini (yoksa 404) |
| POST `/api/train` | Modeli yeniden eğitir; gövde `{"model": "LogisticRegression"}` isteğe bağlıdır (bilinmeyen model için 400) |

`model` verilmezse LogisticRegression'ın son eğitimi kullanılır.

## Postman

1. Postman'de **Import** ile `postman/churn_api.postman_collection.json` dosyasını aç.
2. `base_url` değişkeni `http://localhost:5000` olarak gelir.
3. Koleksiyonu **Run** ile çalıştır: 9 istek ve durum kodu testleri (200, 201, 400, 404).

## Yerel geliştirme (Docker'sız Python)

Bu yolda yalnızca veritabanı Docker'da çalışır; Python dosyaları bilgisayarda çalışır.

1. Yalnızca veritabanını başlat (ilk açılışta tablolar `schema.sql` ile kurulur):
   ```
   docker compose up -d db
   ```
2. Sanal ortam ve kütüphaneler:
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Proje klasöründe `.env` dosyası oluştur (depoya yüklenmez):
   ```
   DB_USER=churn_user
   DB_PASSWORD=churn_pass
   DB_HOST=localhost
   DB_PORT=5433
   DB_NAME=churn_db
   ```
4. Veriyi yükle ve modelleri eğit:
   ```
   python load_data.py
   python model_egit.py
   ```
5. İlişkisel ve JSONB yapı karşılaştırması (isteğe bağlı):
   ```
   python jsonb_karsilastirma.py
   ```
6. İki ayrı terminalde API'yi ve arayüzü aç:
   ```
   python api.py
   streamlit run app.py
   ```

## Sonuçlar

Test kümesi: 1409 müşteri (%20, sınıf oranı korunarak ayrıldı).

| Model | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| Logistic Regression | 0.7928 | 0.6331 | 0.5214 | 0.5718 |
| Random Forest | 0.7906 | 0.6386 | 0.4866 | 0.5524 |

**Veri yapısının etkisi:**

| | İlişkisel | JSONB |
|---|---|---|
| Sorgu süresi (ms) | 40.4 | 67.9 |
| Disk alanı (KB) | 2728 | 4328 |
| Model F1 | 0.5718 | 0.5718 |

İlişkisel yapı daha hızlı ve daha az yer kaplıyor; model başarısı iki yapıda aynı.

## Veri kaynağı
- IBM, Telco Customer Churn: https://github.com/IBM/telco-customer-churn-on-icp4d
- Kaggle: https://www.kaggle.com/datasets/blastchar/telco-customer-churn