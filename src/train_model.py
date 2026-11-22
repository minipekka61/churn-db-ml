import pandas as pd
from sqlalchemy import create_engine, text
from preprocess import prepare_data
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix

# Veriyi hazırla
# Not: prepare_data()'nın şu sırayla 6 değer döndürdüğü varsayılmıştır:
# X_train, X_test, y_train, y_test, ids_train, ids_test
# Sizin fonksiyonunuzda sıra farklıysa yalnızca bu satırı düzeltin.
X_train, X_test, y_train, y_test, ids_train, ids_test = prepare_data()


def evaluate(name, model):
    """Modeli eğitir, tahmin eder ve sonuçları yazdırır."""
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    print(f"\n{'=' * 50}")
    print(name)
    print("=" * 50)
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    print("Confusion Matrix:")
    print(confusion_matrix(y_test, y_pred))

    return y_pred, y_proba


# Logistic Regression
log_model = LogisticRegression(max_iter=1000)
log_pred, log_proba = evaluate("Logistic Regression", log_model)

# Random Forest
rf_model = RandomForestClassifier(n_estimators=200, random_state=42)
rf_pred, rf_proba = evaluate("Random Forest", rf_model)

# ---------------------------------------------------------------------------
# Tahminleri veritabanına yaz
# ---------------------------------------------------------------------------
engine = create_engine("postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db")

# Etiketleri 'Yes' / 'No' (VARCHAR(3)) formatına çevir.
# Hem 0/1 hem de zaten 'Yes'/'No' olan etiketlerle çalışır.
LABEL_MAP = {1: "Yes", 0: "No", "Yes": "Yes", "No": "No"}


def build_predictions_df(model_name, pred, proba):
    return pd.DataFrame({
        "customer_id": list(ids_test),
        "model_name": model_name,
        "predicted_label": pd.Series(pred).map(LABEL_MAP).values,
        "churn_probability": proba,
    })


# TODO 1: Logistic Regression DataFrame'i
log_df = build_predictions_df("logistic_regression", log_pred, log_proba)

# TODO 2: Random Forest DataFrame'i
rf_df = build_predictions_df("random_forest", rf_pred, rf_proba)

# TODO 3: İkisini birleştir
predictions_df = pd.concat([log_df, rf_df], ignore_index=True)

# Test sırasında verinin çoğalmaması için tabloyu temizle
with engine.begin() as conn:
    conn.execute(text("TRUNCATE predictions RESTART IDENTITY"))

# TODO 4: Veritabanına yaz
predictions_df.to_sql("predictions", engine, if_exists="append", index=False)

print(f"\n{len(predictions_df)} tahmin 'predictions' tablosuna yazıldı.")

# ---------------------------------------------------------------------------
# Logistic Regression özellik ağırlıkları
# ---------------------------------------------------------------------------
# 1-2. Ağırlıkları özellik isimleriyle eşleştirip Series yap
coefs = pd.Series(log_model.coef_[0], index=X_train.columns)

# 3. Mutlak değere göre sırala, işareti koruyarak en büyük 10'u yazdır
top10 = coefs.sort_values(key=abs, ascending=False).head(10)

print("\nLogistic Regression - mutlak değere göre en etkili 10 özellik:")
print(top10)