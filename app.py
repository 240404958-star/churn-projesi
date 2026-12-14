import pandas as pd
import streamlit as st
from sqlalchemy import text
from db import get_engine

st.set_page_config(page_title="Musteri Kaybi Tahmini", layout="wide")


@st.cache_resource
def baglanti():
    return get_engine()


def sorgula(sql, parametreler=None):
    """Her ekran verisini dogrudan veritabanindan okur."""
    with baglanti().connect() as conn:
        return pd.read_sql(text(sql), conn, params=parametreler)


st.title("Telekom Musteri Kaybi (Churn) Tahmini")
st.caption("PostgreSQL + scikit-learn | Veriler ve tahminler veritabanindan okunur")

# --- 1) Model karsilastirmasi (model_runs tablosu) ---
st.header("1. Model performansi")
runs = sorgula("""
    SELECT run_id, model_name, run_at, accuracy, precision_score,
           recall, f1_score
    FROM model_runs
    ORDER BY run_id
""")
if runs.empty:
    st.warning("Henuz model egitilmedi. Once model_egit.py calistirin.")
    st.stop()

st.dataframe(runs, hide_index=True, width="stretch")
metrik_grafik = runs.set_index("model_name")[
    ["accuracy", "precision_score", "recall", "f1_score"]].astype(float)
st.bar_chart(metrik_grafik.T, stack=False)

# Gosterilecek model: secilen modelin en son egitimi
model_adi = st.selectbox("Tahminleri gosterilecek model",
                         runs["model_name"].unique())
run_id = int(runs[runs["model_name"] == model_adi]["run_id"].max())

# --- 2) Sozlesme turune gore gercek ve tahmin edilen kayip ---
st.header("2. Sozlesme turune gore ayrilma orani")
sozlesme = sorgula("""
    SELECT ct.name AS sozlesme,
           ROUND(AVG(a.churn::int) * 100, 1) AS gercek_yuzde,
           ROUND(AVG(p.predicted_churn::int) * 100, 1) AS tahmin_yuzde
    FROM accounts a
    JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
    JOIN predictions p ON p.customer_id = a.customer_id AND p.run_id = :run
    GROUP BY ct.name
    ORDER BY gercek_yuzde DESC
""", {"run": run_id})
st.bar_chart(sozlesme.set_index("sozlesme").astype(float), stack=False)

# --- 3) En riskli musteriler ---
st.header("3. Ayrilma riski en yuksek 10 musteri")
riskli = sorgula("""
    SELECT p.customer_id, p.churn_probability, ct.name AS sozlesme,
           a.tenure_months, a.monthly_charges, a.churn AS gercekte_ayrildi
    FROM predictions p
    JOIN accounts a ON a.customer_id = p.customer_id
    JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
    WHERE p.run_id = :run
    ORDER BY p.churn_probability DESC
    LIMIT 10
""", {"run": run_id})
st.dataframe(riskli, hide_index=True, width="stretch")

# --- 4) Musteri sorgulama ---
st.header("4. Musteri sorgula")
musteriler = sorgula("SELECT customer_id FROM customers ORDER BY customer_id")
secilen = st.selectbox("Musteri numarasi", musteriler["customer_id"])

detay = sorgula("""
    SELECT c.gender, c.senior_citizen, a.tenure_months, ct.name AS sozlesme,
           pm.name AS odeme, it.name AS internet, a.monthly_charges,
           a.churn, p.churn_probability, p.predicted_churn
    FROM customers c
    JOIN accounts a ON a.customer_id = c.customer_id
    JOIN services s ON s.customer_id = c.customer_id
    JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
    JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
    JOIN internet_types it ON it.internet_type_id = s.internet_type_id
    JOIN predictions p ON p.customer_id = c.customer_id AND p.run_id = :run
    WHERE c.customer_id = :cid
""", {"run": run_id, "cid": secilen}).iloc[0]

olasilik = float(detay["churn_probability"])
sol, sag = st.columns(2)
with sol:
    st.metric("Ayrilma olasiligi", f"%{olasilik * 100:.1f}")
    st.progress(olasilik)
    if detay["predicted_churn"]:
        st.error("Model tahmini: AYRILACAK")
    else:
        st.success("Model tahmini: KALACAK")
    st.write("Gercekte:", "Ayrildi" if detay["churn"] else "Kaldi")
with sag:
    st.write({
        "Cinsiyet": detay["gender"],
        "65 yas ustu": bool(detay["senior_citizen"]),
        "Musterilik suresi (ay)": int(detay["tenure_months"]),
        "Sozlesme": detay["sozlesme"],
        "Odeme yontemi": detay["odeme"],
        "Internet": detay["internet"],
        "Aylik ucret": float(detay["monthly_charges"]),
    })