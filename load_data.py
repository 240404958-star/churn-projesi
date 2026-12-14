import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# 1) Veritabanina baglan
load_dotenv()
url = (
    f"postgresql+psycopg://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)
engine = create_engine(url)

# 2) CSV'yi oku (sadece bir kez, veritabanina aktarmak icin)
df = pd.read_csv("data/telco_churn.csv")
print("CSV okundu:", df.shape)

# 3) Temizlik: TotalCharges bazi satirlarda bosluk, sayiya cevir
df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
print("Bos TotalCharges sayisi:", df["TotalCharges"].isna().sum())

def evet_hayir(seri):
    return seri.map({"Yes": True, "No": False})

with engine.begin() as conn:
    # 4) Tekrar calistirilabilsin diye eski veriyi sil
    conn.execute(text(
        "TRUNCATE customers, contract_types, payment_methods, internet_types "
        "RESTART IDENTITY CASCADE"
    ))

    # 5) Sozluk tablolarini doldur ve isim -> id haritasini al
    def sozluk_doldur(tablo, id_sutunu, csv_sutunu):
        for deger in sorted(df[csv_sutunu].unique()):
            conn.execute(text(f"INSERT INTO {tablo} (name) VALUES (:n)"), {"n": deger})
        satirlar = conn.execute(text(f"SELECT name, {id_sutunu} FROM {tablo}")).all()
        return dict(satirlar)

    contract_map = sozluk_doldur("contract_types", "contract_type_id", "Contract")
    payment_map = sozluk_doldur("payment_methods", "payment_method_id", "PaymentMethod")
    internet_map = sozluk_doldur("internet_types", "internet_type_id", "InternetService")

    # 6) customers
    customers = pd.DataFrame({
        "customer_id": df["customerID"],
        "gender": df["gender"],
        "senior_citizen": df["SeniorCitizen"].astype(bool),
        "partner": evet_hayir(df["Partner"]),
        "dependents": evet_hayir(df["Dependents"]),
    })
    customers.to_sql("customers", conn, if_exists="append", index=False)

    # 7) accounts
    accounts = pd.DataFrame({
        "customer_id": df["customerID"],
        "tenure_months": df["tenure"],
        "contract_type_id": df["Contract"].map(contract_map),
        "payment_method_id": df["PaymentMethod"].map(payment_map),
        "paperless_billing": evet_hayir(df["PaperlessBilling"]),
        "monthly_charges": df["MonthlyCharges"],
        "total_charges": df["TotalCharges"],
        "churn": evet_hayir(df["Churn"]),
    })
    accounts.to_sql("accounts", conn, if_exists="append", index=False)

    # 8) services
    services = pd.DataFrame({
        "customer_id": df["customerID"],
        "phone_service": evet_hayir(df["PhoneService"]),
        "multiple_lines": df["MultipleLines"],
        "internet_type_id": df["InternetService"].map(internet_map),
        "online_security": df["OnlineSecurity"],
        "online_backup": df["OnlineBackup"],
        "device_protection": df["DeviceProtection"],
        "tech_support": df["TechSupport"],
        "streaming_tv": df["StreamingTV"],
        "streaming_movies": df["StreamingMovies"],
    })
    services.to_sql("services", conn, if_exists="append", index=False)

# 9) Kontrol: her tabloda kac satir var
with engine.connect() as conn:
    for tablo in ["contract_types", "payment_methods", "internet_types",
                  "customers", "accounts", "services"]:
        sayi = conn.execute(text(f"SELECT COUNT(*) FROM {tablo}")).scalar()
        print(f"{tablo}: {sayi} satir")