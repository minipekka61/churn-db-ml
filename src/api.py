import pandas as pd
from flask import Flask, jsonify, request
from flasgger import Swagger
from sqlalchemy import text
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score

from db import engine

app = Flask(__name__)
Swagger(app)

VALID_MODELS = ["logistic_regression", "random_forest"]


def check_model(model):
    return model in VALID_MODELS


@app.route("/health")
def health():
    """API ve veritabanı durumu
    ---
    responses:
      200:
        description: API ve veritabanı çalışıyor
      500:
        description: Veritabanına bağlanılamadı
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500


@app.route("/predictions")
def predictions():
    """En yüksek churn riskli müşteriler
    ---
    parameters:
      - name: model
        in: query
        type: string
        enum: [logistic_regression, random_forest]
        default: logistic_regression
      - name: limit
        in: query
        type: integer
        default: 10
    responses:
      200:
        description: Müşteri listesi (churn olasılığına göre azalan)
      400:
        description: Geçersiz model veya limit
    """
    model = request.args.get("model", "logistic_regression")
    if not check_model(model):
        return jsonify({"error": f"Geçersiz model. Seçenekler: {VALID_MODELS}"}), 400
    try:
        limit = int(request.args.get("limit", 10))
    except ValueError:
        return jsonify({"error": "limit sayı olmalı"}), 400
    if not 1 <= limit <= 500:
        return jsonify({"error": "limit 1 ile 500 arasında olmalı"}), 400

    query = text("""
        SELECT c.customer_id, c.gender, c.tenure_months,
               CAST(ct.monthly_charge AS FLOAT) AS monthly_charge,
               ct.contract_type,
               CAST(p.churn_probability AS FLOAT) AS churn_probability,
               p.predicted_label
        FROM predictions p
        JOIN customers c  ON c.customer_id = p.customer_id
        JOIN contracts ct ON ct.customer_id = c.customer_id
        WHERE p.model_name = :model
        ORDER BY p.churn_probability DESC
        LIMIT :n
    """)
    df = pd.read_sql(query, engine, params={"model": model, "n": limit})
    return jsonify(df.to_dict(orient="records"))


@app.route("/predictions/summary")
def summary():
    """Seçilen modelin Yes/No tahmin dağılımı
    ---
    parameters:
      - name: model
        in: query
        type: string
        enum: [logistic_regression, random_forest]
        default: logistic_regression
    responses:
      200:
        description: Etiket başına tahmin sayısı
      400:
        description: Geçersiz model
    """
    model = request.args.get("model", "logistic_regression")
    if not check_model(model):
        return jsonify({"error": f"Geçersiz model. Seçenekler: {VALID_MODELS}"}), 400

    query = text("""
        SELECT predicted_label, COUNT(*) AS adet
        FROM predictions
        WHERE model_name = :model
        GROUP BY predicted_label
    """)
    df = pd.read_sql(query, engine, params={"model": model})
    return jsonify(df.to_dict(orient="records"))


@app.route("/customers/<customer_id>")
def customer(customer_id):
    """Bir müşterinin bilgileri ve model tahminleri
    ---
    parameters:
      - name: customer_id
        in: path
        type: string
        required: true
        description: Örnek 5019-GQVCR
    responses:
      200:
        description: Müşteri bilgisi ve tahminler
      404:
        description: Müşteri bulunamadı
    """
    info_query = text("""
        SELECT c.customer_id, c.gender, c.age, c.tenure_months,
               ct.contract_type, ct.payment_method,
               CAST(ct.monthly_charge AS FLOAT) AS monthly_charge,
               ct.churn_label AS actual_churn
        FROM customers c
        JOIN contracts ct ON ct.customer_id = c.customer_id
        WHERE c.customer_id = :cid
    """)
    info = pd.read_sql(info_query, engine, params={"cid": customer_id})
    if info.empty:
        return jsonify({"error": "Müşteri bulunamadı"}), 404

    pred_query = text("""
        SELECT model_name, predicted_label,
               CAST(churn_probability AS FLOAT) AS churn_probability
        FROM predictions
        WHERE customer_id = :cid
    """)
    preds = pd.read_sql(pred_query, engine, params={"cid": customer_id})

    result = info.iloc[0].to_dict()
    result["predictions"] = preds.to_dict(orient="records")
    return jsonify(result)


@app.route("/metrics")
def metrics():
    """Modellerin test setindeki performansı (veritabanından hesaplanır)
    ---
    responses:
      200:
        description: Model başına precision, recall, F1 ve accuracy
    """
    query = text("""
        SELECT p.model_name, p.predicted_label, k.churn_label
        FROM predictions p
        JOIN contracts k ON k.customer_id = p.customer_id
    """)
    df = pd.read_sql(query, engine)

    result = {}
    for name, g in df.groupby("model_name"):
        y_true = g["churn_label"] == "Yes"
        y_pred = g["predicted_label"] == "Yes"
        result[name] = {
            "test_samples": int(len(g)),
            "precision": round(float(precision_score(y_true, y_pred)), 3),
            "recall": round(float(recall_score(y_true, y_pred)), 3),
            "f1": round(float(f1_score(y_true, y_pred)), 3),
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 3),
        }
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)