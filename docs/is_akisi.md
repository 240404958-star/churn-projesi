# Uçtan Uca İş Akışı

```mermaid
flowchart TD
    KUL(["Kullanıcı: docker compose up -d --build"])
    CSV["data/telco_churn.csv<br/>7043 müşteri, 21 sütun"]
    SCHEMA["schema.sql"]

    subgraph DOCKER["Docker Compose: tek makine, ortak ağ"]
        DB[("db: PostgreSQL 17<br/>8 tablo")]
        INIT["init: baslangic.py"]
        S1{"customers boş mu?"}
        LOAD["load_data.py<br/>CSV okur, temizler, tablolara yazar"]
        S2{"model_runs boş mu?"}
        TRAIN["model_egit.py<br/>veri_hazirlik.py ile 6 tablo JOIN<br/>LogisticRegression + RandomForest"]
        BITTI["init kapanır: Exited 0"]
        API["api: Flask api.py :5000<br/>Swagger /apidocs<br/>POST /api/train egit() çağırır"]
        UI["ui: Streamlit app.py :8501"]
    end

    TARAYICI(["Tarayıcı"])
    POSTMAN(["Postman / Swagger"])

    KUL -->|"1. konteynerleri başlatır"| DB
    SCHEMA -->|"2. volume boşsa tabloları kurar"| DB
    DB -->|"3. healthy olunca"| INIT
    INIT --> S1
    S1 -->|Evet| LOAD
    CSV --> LOAD
    LOAD -->|"INSERT 7043 müşteri"| DB
    LOAD --> S2
    S1 -->|Hayır| S2
    S2 -->|Evet| TRAIN
    DB -->|"SELECT ile veri çekilir"| TRAIN
    TRAIN -->|"INSERT model_runs + predictions"| DB
    TRAIN --> BITTI
    S2 -->|Hayır| BITTI
    BITTI -->|"4. başarıyla bitince"| API
    API <-->|"SQL sorguları"| DB
    UI -->|"HTTP GET ve POST /api/train"| API
    TARAYICI -->|"localhost:8501"| UI
    POSTMAN -->|"localhost:5000"| API
```