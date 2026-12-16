from datetime import datetime
from decimal import Decimal

from flask import Flask, jsonify, request
from flasgger import Swagger
from sqlalchemy import text
from db import get_engine
from model_egit import egit, modelleri_hazirla

app = Flask(__name__)
app.json.sort_keys = False
app.config["SWAGGER"] = {"title": "Churn API", "uiversion": 3}
Swagger(app)

engine = get_engine()


def sorgula(sql, parametreler=None):
    """SQL'i calistirir, sonucu JSON'a uygun bir listeye cevirir."""
    with engine.connect() as conn:
        satirlar = conn.execute(text(sql), parametreler or {}).mappings().all()
    sonuc = []
    for satir in satirlar:
        kayit = {}
        for anahtar, deger in satir.items():
            if isinstance(deger, Decimal):
                deger = float(deger)
            elif isinstance(deger, datetime):
                deger = deger.isoformat(timespec="seconds")
            kayit[anahtar] = deger
        sonuc.append(kayit)
    return sonuc


def son_run_id(model_adi):
    """Secilen modelin en son egitiminin numarasini bulur."""
    kayit = sorgula("SELECT MAX(run_id) AS run_id FROM model_runs "
                    "WHERE model_name = :ad", {"ad": model_adi})
    return kayit[0]["run_id"]


@app.get("/api/health")
def saglik():
    """API ve veritabani ayakta mi?
    ---
    tags: [Sistem]
    responses:
      200:
        description: Her sey calisiyor
    """
    sorgula("SELECT 1")
    return jsonify({"durum": "calisiyor", "veritabani": "bagli"})


@app.get("/api/model-runs")
def model_runs():
    """Butun model egitimlerinin metrikleri (model_runs tablosu)
    ---
    tags: [Modeller]
    responses:
      200:
        description: Egitim listesi
    """
    return jsonify(sorgula("""
        SELECT run_id, model_name, run_at, train_size, test_size,
               accuracy, precision_score, recall, f1_score, params
        FROM model_runs
        ORDER BY run_id
    """))


@app.get("/api/stats/contract")
def sozlesme_istatistigi():
    """Sozlesme turune gore gercek ve tahmin edilen ayrilma yuzdesi
    ---
    tags: [Istatistik]
    parameters:
      - name: model
        in: query
        type: string
        default: LogisticRegression
        description: Hangi modelin tahminleri kullanilsin
    responses:
      200:
        description: Sozlesme turu basina yuzdeler
      404:
        description: Bu modelle egitim yok
    """
    run_id = son_run_id(request.args.get("model", "LogisticRegression"))
    if run_id is None:
        return jsonify({"hata": "Bu modelle egitim yok"}), 404
    return jsonify(sorgula("""
        SELECT ct.name AS sozlesme,
               ROUND(AVG(a.churn::int) * 100, 1) AS gercek_yuzde,
               ROUND(AVG(p.predicted_churn::int) * 100, 1) AS tahmin_yuzde
        FROM accounts a
        JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
        JOIN predictions p ON p.customer_id = a.customer_id
                          AND p.run_id = :run
        GROUP BY ct.name
        ORDER BY gercek_yuzde DESC
    """, {"run": run_id}))


@app.get("/api/predictions/top-risk")
def en_riskli():
    """Ayrilma olasiligi en yuksek musteriler
    ---
    tags: [Tahminler]
    parameters:
      - name: model
        in: query
        type: string
        default: LogisticRegression
      - name: limit
        in: query
        type: integer
        default: 10
        description: Kac musteri gelsin (1-100)
    responses:
      200:
        description: Riskli musteri listesi
      404:
        description: Bu modelle egitim yok
    """
    run_id = son_run_id(request.args.get("model", "LogisticRegression"))
    if run_id is None:
        return jsonify({"hata": "Bu modelle egitim yok"}), 404
    limit = min(max(request.args.get("limit", 10, type=int), 1), 100)
    return jsonify(sorgula("""
        SELECT p.customer_id, p.churn_probability, ct.name AS sozlesme,
               a.tenure_months, a.monthly_charges,
               a.churn AS gercekte_ayrildi
        FROM predictions p
        JOIN accounts a ON a.customer_id = p.customer_id
        JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
        WHERE p.run_id = :run
        ORDER BY p.churn_probability DESC
        LIMIT :limit
    """, {"run": run_id, "limit": limit}))


@app.get("/api/customers")
def musteriler():
    """Butun musteri numaralari
    ---
    tags: [Musteriler]
    responses:
      200:
        description: Musteri numarasi listesi
    """
    kayitlar = sorgula("SELECT customer_id FROM customers ORDER BY customer_id")
    return jsonify([k["customer_id"] for k in kayitlar])


@app.get("/api/customers/<customer_id>")
def musteri_detay(customer_id):
    """Tek bir musterinin bilgileri ve modelin tahmini
    ---
    tags: [Musteriler]
    parameters:
      - name: customer_id
        in: path
        type: string
        required: true
        default: 7590-VHVEG
      - name: model
        in: query
        type: string
        default: LogisticRegression
    responses:
      200:
        description: Musteri detayi
      404:
        description: Musteri ya da egitim bulunamadi
    """
    run_id = son_run_id(request.args.get("model", "LogisticRegression"))
    if run_id is None:
        return jsonify({"hata": "Bu modelle egitim yok"}), 404
    kayit = sorgula("""
        SELECT c.customer_id, c.gender, c.senior_citizen, a.tenure_months,
               ct.name AS sozlesme, pm.name AS odeme, it.name AS internet,
               a.monthly_charges, a.churn, p.churn_probability,
               p.predicted_churn
        FROM customers c
        JOIN accounts a ON a.customer_id = c.customer_id
        JOIN services s ON s.customer_id = c.customer_id
        JOIN contract_types ct ON ct.contract_type_id = a.contract_type_id
        JOIN payment_methods pm ON pm.payment_method_id = a.payment_method_id
        JOIN internet_types it ON it.internet_type_id = s.internet_type_id
        JOIN predictions p ON p.customer_id = c.customer_id
                          AND p.run_id = :run
        WHERE c.customer_id = :cid
    """, {"run": run_id, "cid": customer_id})
    if not kayit:
        return jsonify({"hata": "Musteri bulunamadi"}), 404
    return jsonify(kayit[0])


@app.post("/api/train")
def model_egit_ucu():
    """Modeli yeniden egitir, sonuclari veritabanina yazar
    ---
    tags: [Modeller]
    parameters:
      - name: body
        in: body
        required: false
        schema:
          type: object
          properties:
            model:
              type: string
              example: LogisticRegression
              description: Bos birakilirsa iki model de egitilir
    responses:
      201:
        description: Egitim bitti, yeni run_id ve metrikler
      400:
        description: Bilinmeyen model adi
    """
    govde = request.get_json(silent=True) or {}
    model_adi = govde.get("model")
    gecerli = list(modelleri_hazirla())
    if model_adi and model_adi not in gecerli:
        return jsonify({"hata": "Bilinmeyen model",
                        "gecerli_modeller": gecerli}), 400
    sonuclar = egit([model_adi] if model_adi else None, engine)
    return jsonify(sonuclar), 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)