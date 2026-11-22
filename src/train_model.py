from preprocess import prepare_data
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix

# 1. Veriyi hazırla
# Not: prepare_data()'nın (X_train, X_test, y_train, y_test, ids_train, ids_test) döndürdüğü varsayılmıştır.
# Kendi fonksiyonunuz farklı sırada/sayıda değer döndürüyorsa burayı uyarlayın.
X_train, X_test, y_train, y_test, ids_train, ids_test = prepare_data()


def evaluate(name, model):
    """Modeli eğitir, tahmin eder ve sonuçları yazdırır."""
    # 3. Eğit
    model.fit(X_train, y_train)

    # 4. Etiketler ve churn olasılıkları
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    # 5. Sonuçları yazdır
    print(f"\n{'=' * 50}")
    print(name)
    print("=" * 50)
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    print("Confusion Matrix:")
    print(confusion_matrix(y_test, y_pred))
    print("\nİlk 5 churn olasılığı:", y_proba[:5].round(3))

    return y_pred, y_proba


# 2. Logistic Regression
log_model = LogisticRegression(max_iter=1000)
log_pred, log_proba = evaluate("Logistic Regression", log_model)

# 6. Random Forest
rf_model = RandomForestClassifier(n_estimators=200, random_state=42)
rf_pred, rf_proba = evaluate("Random Forest", rf_model)