import time
import pandas as pd
from sqlalchemy import text
from db import get_engine

# Modelin kullanacagi veriyi tablolari birlestirerek ceken SQL sorgusu
SORGU = """
SELECT
    c.customer_id,
    c.gender,
    c.senior_citizen,
    c.partner,
    c.dependents,
    a.tenure_months,
    ct.name AS contract,
    pm.name AS payment_method,
    a.paperless_billing,
    a.monthly_charges,
    a.total_charges,
    s.phone_service,
    s.multiple_lines,
    it.name AS internet_service,
    s.online_security,
    s.online_backup,
    s.device_protection,
    s.tech_support,
    s.streaming_tv,
    s.streaming_movies,
    a.churn
FROM customers c
JOIN accounts a         ON a.customer_id = c.customer_id
JOIN services s         ON s.customer_id = c.customer_id
JOIN contract_types ct  ON ct.contract_type_id = a.contract_type_id
JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
JOIN internet_types it  ON it.internet_type_id = s.internet_type_id
ORDER BY c.customer_id;
"""


def veriyi_cek(engine):
    """Veriyi CSV'den degil, SQL sorgusuyla veritabanindan ceker."""
    baslangic = time.perf_counter()
    with engine.connect() as conn:
        df = pd.read_sql(text(SORGU), conn)
    sure = time.perf_counter() - baslangic
    return df, sure


def on_isle(df):
    """Ham veriyi modelin anlayacagi sayisal tabloya cevirir."""
    df = df.copy()

    # 1) Eksik deger: yeni musterilerin toplam ucreti henuz yok, 0 kabul et
    df["total_charges"] = df["total_charges"].fillna(0).astype(float)
    df["monthly_charges"] = df["monthly_charges"].astype(float)

    # 2) Hedef (y) ve musteri numaralarini ayir
    y = df["churn"].astype(int)
    musteri_idleri = df["customer_id"]
    X = df.drop(columns=["churn", "customer_id"])

    # 3) True/False sutunlarini 1/0 yap
    bool_sutunlar = X.select_dtypes(include="bool").columns
    X[bool_sutunlar] = X[bool_sutunlar].astype(int)

    # 4) Yazi (kategorik) sutunlarini one-hot encoding ile sayiya cevir
    kategorik = X.select_dtypes(include=["object", "string"]).columns
    X = pd.get_dummies(X, columns=kategorik, drop_first=True, dtype=int)

    return X, y, musteri_idleri


if __name__ == "__main__":
    engine = get_engine()
    df, sure = veriyi_cek(engine)
    print(f"Veritabanindan {len(df)} satir cekildi ({sure:.3f} saniye)")
    print("Bos deger sayisi:", int(df.isna().sum().sum()))

    X, y, _ = on_isle(df)
    print("Ozellik tablosu (X):", X.shape)
    print("Ayrilan musteri orani: %", round(y.mean() * 100, 1))
    print("Ilk 10 ozellik:", list(X.columns[:10]))