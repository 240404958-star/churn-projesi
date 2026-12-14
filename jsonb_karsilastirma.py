import statistics
import time
import pandas as pd
from sqlalchemy import text
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from db import get_engine
from veri_hazirlik import SORGU, on_isle

TEKRAR = 20

# 1) Ayni veriyi JSONB dokuman yapisinda da sakla
JSON_TABLO_OLUSTUR = """
DROP TABLE IF EXISTS customers_json;
CREATE TABLE customers_json (
    customer_id VARCHAR(20) PRIMARY KEY,
    data JSONB NOT NULL
);
INSERT INTO customers_json (customer_id, data)
SELECT t.customer_id, to_jsonb(t) - 'customer_id'
FROM ({sorgu}) AS t;
""".format(sorgu=SORGU.strip().rstrip(";"))

JSON_SORGU = "SELECT customer_id, data FROM customers_json ORDER BY customer_id;"


def iliskisel_cek(conn):
    return pd.read_sql(text(SORGU), conn)


def json_cek(conn):
    satirlar = conn.execute(text(JSON_SORGU)).all()
    # Her satirdaki JSON dokumanini sutunlara ac
    return pd.DataFrame([{"customer_id": cid, **veri} for cid, veri in satirlar])


def sure_olc(fonksiyon, conn):
    sureler = []
    for _ in range(TEKRAR):
        bas = time.perf_counter()
        df = fonksiyon(conn)
        sureler.append(time.perf_counter() - bas)
    return statistics.median(sureler), df


def model_dene(df):
    X, y, _ = on_isle(df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    return accuracy_score(y_test, y_pred), f1_score(y_test, y_pred)


engine = get_engine()
with engine.begin() as conn:
    for komut in JSON_TABLO_OLUSTUR.split(";"):
        if komut.strip():
            conn.execute(text(komut))

with engine.connect() as conn:
    # 2) Sorgu sureleri (20 tekrarin ortancasi)
    iliskisel_sure, df_iliskisel = sure_olc(iliskisel_cek, conn)
    json_sure, df_json = sure_olc(json_cek, conn)

    # 3) Diskte kapladiklari alan
    iliskisel_boyut = conn.execute(text("""
        SELECT SUM(pg_total_relation_size(t))
        FROM unnest(ARRAY['customers', 'accounts', 'services', 'contract_types',
                          'payment_methods', 'internet_types']) AS t
    """)).scalar()
    json_boyut = conn.execute(text(
        "SELECT pg_total_relation_size('customers_json')")).scalar()

# 4) Iki yapidan gelen veriyle ayni modeli egit
df_json = df_json[df_iliskisel.columns]
acc_i, f1_i = model_dene(df_iliskisel)
acc_j, f1_j = model_dene(df_json)

print(f"{'':22}{'Iliskisel':>12}{'JSONB':>12}")
print(f"{'Sorgu suresi (ms)':22}{iliskisel_sure*1000:12.1f}{json_sure*1000:12.1f}")
print(f"{'Disk alani (KB)':22}{iliskisel_boyut/1024:12.0f}{json_boyut/1024:12.0f}")
print(f"{'Model accuracy':22}{acc_i:12.4f}{acc_j:12.4f}")
print(f"{'Model F1':22}{f1_i:12.4f}{f1_j:12.4f}")