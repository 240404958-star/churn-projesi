# Telekom Müşteri Kaybı (Churn) Tahmini: PostgreSQL + Makine Öğrenmesi

Veritabanı Yönetim Sistemleri dersi dönem projesi. Hazır bir veri seti PostgreSQL veritabanına aktarılır, model verisini SQL sorgusuyla veritabanından çeker, eğitilen modelin sonuçları tekrar veritabanına yazılır ve Streamlit arayüzünde veritabanından okunarak gösterilir.

## Mimari

```
CSV (bir kez) → load_data.py → PostgreSQL (Docker)
                                  ↓ SQL sorgusu (JOIN)
                            veri_hazirlik.py → model_egit.py (LogReg, RandomForest)
                                  ↓ INSERT
                     model_runs + predictions tabloları
                                  ↓ SQL sorgusu
                              app.py (Streamlit)
```

## Kullanılan teknolojiler
- PostgreSQL 17 (Docker)
- Python 3.13, pandas, scikit-learn, SQLAlchemy, psycopg
- Streamlit

## Veritabanı tasarımı
- **customers**, **accounts**, **services**: müşteri, sözleşme ve hizmet bilgileri (normalize edilmiş)
- **contract_types**, **payment_methods**, **internet_types**: sözlük (lookup) tabloları
- **model_runs**: her eğitimin metrikleri (accuracy, precision, recall, F1) ve parametreleri (JSONB)
- **predictions**: her müşteri için ayrılma olasılığı ve tahmin

## Kurulum ve çalıştırma

1. Veritabanını başlat:
   ```
   docker compose up -d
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
4. Tabloları oluştur ve veriyi yükle:
   ```
   Get-Content schema.sql | docker exec -i churn_db psql -U churn_user -d churn_db
   python load_data.py
   ```
5. Modeli eğit, sonuçları veritabanına yaz:
   ```
   python model_egit.py
   ```
6. İlişkisel ve JSONB yapı karşılaştırması:
   ```
   python jsonb_karsilastirma.py
   ```
7. Arayüzü aç:
   ```
   streamlit run app.py
   ```

## Sonuçlar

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