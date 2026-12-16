import random
import re
import string

import pandas as pd
from flask import Flask, jsonify, request
from flasgger import Swagger
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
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
    result = get_customer(customer_id)
    if result is None:
        return jsonify({"error": "Müşteri bulunamadı"}), 404
    return jsonify(result)


def get_customer(customer_id):
    """Müşteri bilgisi + model tahminleri. Müşteri yoksa None döner."""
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
        return None

    pred_query = text("""
        SELECT model_name, predicted_label,
               CAST(churn_probability AS FLOAT) AS churn_probability
        FROM predictions
        WHERE customer_id = :cid
    """)
    preds = pd.read_sql(pred_query, engine, params={"cid": customer_id})

    result = info.iloc[0].to_dict()
    result["predictions"] = preds.to_dict(orient="records")
    return result


# ---------------------------------------------------------------------------
# Veri ekleme: yeni müşteri (customers + services + contracts tek transaction)
# ---------------------------------------------------------------------------
YES_NO = ["Yes", "No"]
CHOICES = {
    "gender": ["Male", "Female"],
    "married": YES_NO,
    "phone_service": YES_NO,
    "multiple_lines": YES_NO,
    "internet_service": YES_NO,
    "internet_type": ["DSL", "Fiber Optic", "Cable"],
    "online_security": YES_NO,
    "online_backup": YES_NO,
    "device_protection_plan": YES_NO,
    "premium_tech_support": YES_NO,
    "streaming_tv": YES_NO,
    "streaming_movies": YES_NO,
    "streaming_music": YES_NO,
    "unlimited_data": YES_NO,
    "offer": ["Offer A", "Offer B", "Offer C", "Offer D", "Offer E"],
    "contract_type": ["Month-to-Month", "One Year", "Two Year"],
    "paperless_billing": YES_NO,
    "payment_method": ["Bank Withdrawal", "Credit Card", "Mailed Check"],
    "churn_label": YES_NO,
}
# alan: (en küçük, en büyük, tam sayı mı)
NUMBERS = {
    "age": (18, 120, True),
    "number_of_dependents": (0, 20, True),
    "number_of_referrals": (0, 50, True),
    "tenure_months": (0, 120, True),
    "zip_code": (1, 99999, True),
    "avg_monthly_long_distance_charges": (0, 1000, False),
    "avg_monthly_gb_download": (0, 10000, False),
    "monthly_charge": (0.01, 1000, False),
    "total_charges": (0, 10_000_000, False),
    "total_refunds": (0, 100_000, False),
    "total_extra_data_charges": (0, 100_000, False),
}
REQUIRED = ["gender", "age", "married", "number_of_dependents", "number_of_referrals",
            "tenure_months", "zip_code", "phone_service", "internet_service",
            "contract_type", "paperless_billing", "payment_method", "monthly_charge",
            "churn_label"]
INTERNET_EXTRAS = ["online_security", "online_backup", "device_protection_plan",
                   "premium_tech_support", "streaming_tv", "streaming_movies",
                   "streaming_music", "unlimited_data"]
ID_PATTERN = re.compile(r"^\d{4}-[A-Z]{5}$")


def validate_customer(body):
    """Gövdeyi doğrular ve tablolara yazılacak temiz değerleri döndürür: (veri, hatalar)."""
    errors = []
    if not isinstance(body, dict):
        return None, ["İstek gövdesi bir JSON nesnesi olmalı"]

    for f in REQUIRED:
        if body.get(f) in (None, ""):
            errors.append(f"{f} zorunlu")

    d = {}
    for f, (lo, hi, is_int) in NUMBERS.items():
        v = body.get(f)
        if v in (None, ""):
            continue
        if isinstance(v, bool):
            errors.append(f"{f} sayı olmalı")
            continue
        try:
            num = float(v)
        except (TypeError, ValueError):
            errors.append(f"{f} sayı olmalı")
            continue
        if is_int and num != int(num):
            errors.append(f"{f} tam sayı olmalı")
            continue
        if not lo <= num <= hi:
            errors.append(f"{f} {lo} ile {hi} arasında olmalı")
            continue
        d[f] = int(num) if is_int else round(num, 2)

    for f, options in CHOICES.items():
        v = body.get(f)
        if v in (None, ""):
            continue
        if v not in options:
            errors.append(f"{f} şunlardan biri olmalı: {options}")
            continue
        d[f] = v

    cid = body.get("customer_id")
    if cid not in (None, ""):
        if not isinstance(cid, str) or not ID_PATTERN.match(cid):
            errors.append("customer_id 1234-ABCDE biçiminde olmalı")
        else:
            d["customer_id"] = cid

    if d.get("internet_service") == "Yes" and "internet_type" not in d:
        errors.append("internet_service Yes ise internet_type zorunlu")

    if errors:
        return None, errors

    # Hizmet yoksa bağlı alanlar veri setindeki gibi "No" / 0 olur
    if d["phone_service"] == "No":
        d["multiple_lines"] = "No"
        d["avg_monthly_long_distance_charges"] = 0.0
    if d["internet_service"] == "No":
        d["internet_type"] = None
        d["avg_monthly_gb_download"] = 0.0
        d["total_extra_data_charges"] = 0.0
        for f in INTERNET_EXTRAS:
            d[f] = "No"

    # Opsiyonel alanların varsayılanları
    d.setdefault("multiple_lines", "No")
    d.setdefault("avg_monthly_long_distance_charges", 0.0)
    d.setdefault("avg_monthly_gb_download", 0.0)
    for f in INTERNET_EXTRAS:
        d.setdefault(f, "No")
    d.setdefault("offer", None)
    d.setdefault("total_refunds", 0.0)
    d.setdefault("total_extra_data_charges", 0.0)
    d.setdefault("total_charges", round(d["monthly_charge"] * d["tenure_months"], 2))

    # Türetilen alanlar (veri setindeki kurallarla birebir aynı)
    d["under_30"] = "Yes" if d["age"] < 30 else "No"
    d["senior_citizen"] = "Yes" if d["age"] >= 65 else "No"
    d["dependents"] = "Yes" if d["number_of_dependents"] > 0 else "No"
    d["referred_a_friend"] = "Yes" if d["number_of_referrals"] > 0 else "No"
    d["total_long_distance_charges"] = round(
        d["avg_monthly_long_distance_charges"] * d["tenure_months"], 2)
    d["total_revenue"] = round(
        d["total_charges"] - d["total_refunds"] + d["total_extra_data_charges"]
        + d["total_long_distance_charges"], 2)
    return d, []


def new_customer_id(conn):
    """Veri setindeki biçimde (1234-ABCDE) kullanılmayan bir ID üretir."""
    while True:
        cid = f"{random.randint(0, 9999):04d}-" + "".join(random.choices(string.ascii_uppercase, k=5))
        exists = conn.execute(text("SELECT 1 FROM customers WHERE customer_id = :c"), {"c": cid}).first()
        if not exists:
            return cid


@app.route("/customers", methods=["POST"])
def create_customer():
    """Yeni müşteri ekler (customers, services ve contracts tablolarına tek transaction ile)
    ---
    consumes:
      - application/json
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required: [gender, age, married, number_of_dependents, number_of_referrals,
                     tenure_months, zip_code, phone_service, internet_service,
                     contract_type, paperless_billing, payment_method, monthly_charge,
                     churn_label]
          properties:
            customer_id: {type: string, example: "", description: "Boş bırakılırsa üretilir (1234-ABCDE)"}
            gender: {type: string, enum: [Male, Female], example: Female}
            age: {type: integer, example: 34}
            married: {type: string, enum: ["Yes", "No"], example: "Yes"}
            number_of_dependents: {type: integer, example: 1}
            number_of_referrals: {type: integer, example: 2}
            tenure_months: {type: integer, example: 12}
            zip_code: {type: integer, example: 90001, description: "locations tablosunda olmalı"}
            phone_service: {type: string, enum: ["Yes", "No"], example: "Yes"}
            multiple_lines: {type: string, enum: ["Yes", "No"], example: "No"}
            avg_monthly_long_distance_charges: {type: number, example: 12.5}
            internet_service: {type: string, enum: ["Yes", "No"], example: "Yes"}
            internet_type: {type: string, enum: [DSL, Fiber Optic, Cable], example: Fiber Optic}
            avg_monthly_gb_download: {type: number, example: 20}
            online_security: {type: string, enum: ["Yes", "No"], example: "No"}
            online_backup: {type: string, enum: ["Yes", "No"], example: "Yes"}
            device_protection_plan: {type: string, enum: ["Yes", "No"], example: "No"}
            premium_tech_support: {type: string, enum: ["Yes", "No"], example: "No"}
            streaming_tv: {type: string, enum: ["Yes", "No"], example: "Yes"}
            streaming_movies: {type: string, enum: ["Yes", "No"], example: "No"}
            streaming_music: {type: string, enum: ["Yes", "No"], example: "No"}
            unlimited_data: {type: string, enum: ["Yes", "No"], example: "Yes"}
            offer: {type: string, enum: [Offer A, Offer B, Offer C, Offer D, Offer E], example: Offer E}
            contract_type: {type: string, enum: [Month-to-Month, One Year, Two Year], example: Month-to-Month}
            paperless_billing: {type: string, enum: ["Yes", "No"], example: "Yes"}
            payment_method: {type: string, enum: [Bank Withdrawal, Credit Card, Mailed Check], example: Credit Card}
            monthly_charge: {type: number, example: 89.9}
            total_charges: {type: number, description: "Boşsa monthly_charge x tenure_months"}
            total_refunds: {type: number, example: 0}
            total_extra_data_charges: {type: number, example: 0}
            churn_label: {type: string, enum: ["Yes", "No"], example: "No"}
    responses:
      201:
        description: Müşteri eklendi, eklenen kayıt döner
      400:
        description: Eksik veya geçersiz alan (hata listesi döner)
      409:
        description: Bu customer_id zaten kayıtlı
    """
    data, errors = validate_customer(request.get_json(silent=True))
    if errors:
        return jsonify({"error": "Geçersiz veri", "details": errors}), 400

    try:
        with engine.begin() as conn:
            zip_ok = conn.execute(text("SELECT 1 FROM locations WHERE zip_code = :z"),
                                  {"z": data["zip_code"]}).first()
            if not zip_ok:
                return jsonify({"error": "Geçersiz veri",
                                "details": [f"zip_code {data['zip_code']} locations tablosunda yok"]}), 400

            if "customer_id" not in data:
                data["customer_id"] = new_customer_id(conn)

            conn.execute(text("""
                INSERT INTO customers (customer_id, gender, age, under_30, senior_citizen, married,
                    dependents, number_of_dependents, zip_code, referred_a_friend,
                    number_of_referrals, tenure_months, quarter)
                VALUES (:customer_id, :gender, :age, :under_30, :senior_citizen, :married,
                    :dependents, :number_of_dependents, :zip_code, :referred_a_friend,
                    :number_of_referrals, :tenure_months, NULL)
            """), data)
            conn.execute(text("""
                INSERT INTO services (customer_id, phone_service, avg_monthly_long_distance_charges,
                    multiple_lines, internet_service, internet_type, avg_monthly_gb_download,
                    online_security, online_backup, device_protection_plan, premium_tech_support,
                    streaming_tv, streaming_movies, streaming_music, unlimited_data)
                VALUES (:customer_id, :phone_service, :avg_monthly_long_distance_charges,
                    :multiple_lines, :internet_service, :internet_type, :avg_monthly_gb_download,
                    :online_security, :online_backup, :device_protection_plan, :premium_tech_support,
                    :streaming_tv, :streaming_movies, :streaming_music, :unlimited_data)
            """), data)
            conn.execute(text("""
                INSERT INTO contracts (customer_id, offer, contract_type, paperless_billing,
                    payment_method, monthly_charge, total_charges, total_refunds,
                    total_extra_data_charges, total_long_distance_charges, total_revenue, churn_label)
                VALUES (:customer_id, :offer, :contract_type, :paperless_billing,
                    :payment_method, :monthly_charge, :total_charges, :total_refunds,
                    :total_extra_data_charges, :total_long_distance_charges, :total_revenue, :churn_label)
            """), data)
    except IntegrityError:
        return jsonify({"error": f"customer_id {data['customer_id']} zaten kayıtlı"}), 409

    created = get_customer(data["customer_id"])
    return jsonify(created), 201, {"Location": f"/customers/{data['customer_id']}"}


@app.route("/locations")
def locations():
    """Posta kodu ve şehir listesi (müşteri ekleme formu için)
    ---
    responses:
      200:
        description: zip_code ve city listesi (şehre göre sıralı)
    """
    df = pd.read_sql(text("SELECT zip_code, city FROM locations ORDER BY city, zip_code"), engine)
    return jsonify(df.to_dict(orient="records"))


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