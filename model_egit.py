import json
import pandas as pd
from sqlalchemy import text
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, confusion_matrix)
from db import get_engine
from veri_hazirlik import veriyi_cek, on_isle

# 1) Veriyi veritabanindan cek ve on isle
engine = get_engine()
df, sorgu_suresi = veriyi_cek(engine)
X, y, musteri_idleri = on_isle(df)
print(f"Veri cekildi: {X.shape} ({sorgu_suresi:.3f} sn)")

# 2) Egitim (%80) ve test (%20) olarak ayir
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# 3) Karsilastiracagimiz iki model
modeller = {
    "LogisticRegression": (
        make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        {"scaler": "StandardScaler", "max_iter": 1000},
    ),
    "RandomForest": (
        RandomForestClassifier(n_estimators=200, max_depth=8, random_state=42),
        {"n_estimators": 200, "max_depth": 8},
    ),
}

for ad, (model, ayarlar) in modeller.items():
    # 4) Egit ve test verisinde olc
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    metrik = {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision": precision_score(y_test, y_pred),
        "recall": recall_score(y_test, y_pred),
        "f1": f1_score(y_test, y_pred),
    }
    print(f"\n=== {ad} ===")
    for k, v in metrik.items():
        print(f"{k:9}: {v:.4f}")
    print("Karisiklik matrisi [[TN FP] [FN TP]]:")
    print(confusion_matrix(y_test, y_pred))

    ayarlar.update({"test_size": 0.2, "random_state": 42,
                    "sorgu_suresi_sn": round(sorgu_suresi, 4)})

    with engine.begin() as conn:
        # 5) Karneyi model_runs tablosuna yaz, yeni run_id'yi al
        run_id = conn.execute(text("""
            INSERT INTO model_runs (model_name, train_size, test_size,
                accuracy, precision_score, recall, f1_score, params)
            VALUES (:ad, :tr, :te, :acc, :prec, :rec, :f1, CAST(:params AS JSONB))
            RETURNING run_id
        """), {
            "ad": ad, "tr": len(X_train), "te": len(X_test),
            "acc": round(metrik["accuracy"], 4),
            "prec": round(metrik["precision"], 4),
            "rec": round(metrik["recall"], 4),
            "f1": round(metrik["f1"], 4),
            "params": json.dumps(ayarlar),
        }).scalar()

        # 6) Tum musteriler icin tahmini predictions tablosuna yaz
        olasilik = model.predict_proba(X)[:, 1]
        tahminler = pd.DataFrame({
            "run_id": run_id,
            "customer_id": musteri_idleri,
            "churn_probability": olasilik.round(4),
            "predicted_churn": olasilik >= 0.5,
        })
        tahminler.to_sql("predictions", conn, if_exists="append", index=False)

    print(f"Veritabanina yazildi: run_id={run_id}, {len(tahminler)} tahmin")