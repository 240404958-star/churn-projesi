import os

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Musteri Kaybi Tahmini", layout="wide")

# API'nin adresi. Docker'da bu deger disaridan verilecek.
API_URL = os.getenv("API_URL", "http://localhost:5000")


def api_get(yol, parametreler=None):
    """API'ye GET istegi atar, gelen JSON'u dondurur."""
    cevap = requests.get(API_URL + yol, params=parametreler, timeout=30)
    cevap.raise_for_status()
    return cevap.json()


st.title("Telekom Musteri Kaybi (Churn) Tahmini")
st.caption("Streamlit -> Flask API -> PostgreSQL | Arayuz verileri API'den alir")

# API ayakta mi? Degilse anlasilir bir uyari ver ve dur.
try:
    api_get("/api/health")
except requests.exceptions.RequestException:
    st.error(f"API'ye ulasilamiyor ({API_URL}). Once 'python api.py' "
             "ile API'yi calistirin.")
    st.stop()

# --- 1) Model karsilastirmasi ---
st.header("1. Model performansi")
runs = pd.DataFrame(api_get("/api/model-runs"))
if runs.empty:
    st.warning("Henuz model egitilmedi. Asagidaki dugmeyle egitebilirsiniz.")
else:
    runs = runs.drop(columns=["params", "train_size", "test_size"])
    st.dataframe(runs, hide_index=True, width="stretch")
    son_egitimler = runs.drop_duplicates("model_name", keep="last")
    metrik_grafik = son_egitimler.set_index("model_name")[
        ["accuracy", "precision_score", "recall", "f1_score"]].astype(float)
    st.bar_chart(metrik_grafik.T, stack=False)

model_adi = st.selectbox("Tahminleri gosterilecek model",
                         ["LogisticRegression", "RandomForest"])

# Modeli arayuzden yeniden egitmek: API'ye POST istegi
if st.button("Bu modeli yeniden egit"):
    with st.spinner("Model egitiliyor..."):
        cevap = requests.post(API_URL + "/api/train",
                              json={"model": model_adi}, timeout=300)
    if cevap.status_code == 201:
        sonuc = cevap.json()[0]
        st.success(f"Egitim bitti: run_id {sonuc['run_id']}, "
                   f"F1 {sonuc['f1']}")
    else:
        st.error(f"Egitim basarisiz: {cevap.text}")

if runs.empty:
    st.stop()

# --- 2) Sozlesme turune gore gercek ve tahmin edilen kayip ---
st.header("2. Sozlesme turune gore ayrilma orani")
sozlesme = pd.DataFrame(api_get("/api/stats/contract", {"model": model_adi}))
st.bar_chart(sozlesme.set_index("sozlesme").astype(float), stack=False)

# --- 3) En riskli musteriler ---
st.header("3. Ayrilma riski en yuksek 10 musteri")
riskli = pd.DataFrame(api_get("/api/predictions/top-risk",
                              {"model": model_adi, "limit": 10}))
st.dataframe(riskli, hide_index=True, width="stretch")

# --- 4) Musteri sorgulama ---
st.header("4. Musteri sorgula")
musteriler = api_get("/api/customers")
secilen = st.selectbox("Musteri numarasi", musteriler)

detay = api_get(f"/api/customers/{secilen}", {"model": model_adi})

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