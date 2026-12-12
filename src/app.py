import os

import pandas as pd
import requests
import streamlit as st

# API adresi ortam değişkeninden okunur. Docker'da http://api:5000 olacak.
API_URL = os.environ.get("API_URL", "http://localhost:5000")

st.title("Müşteri Kaybı (Churn) Tahmin Paneli")


def api_get(path, params=None):
    """API'ye GET isteği atar. Hata olursa ekrana mesaj basıp sayfayı durdurur."""
    try:
        response = requests.get(f"{API_URL}{path}", params=params, timeout=10)
    except requests.exceptions.ConnectionError:
        st.error(f"API'ye ulaşılamıyor ({API_URL}). API çalışıyor mu?")
        st.stop()
    if response.status_code == 404:
        return None
    if response.status_code != 200:
        st.error(f"API hata verdi ({response.status_code}): {response.text}")
        st.stop()
    return response.json()


# Kenar çubuğu
model = st.sidebar.selectbox("Model", ["logistic_regression", "random_forest"])
n = st.sidebar.slider("Gösterilecek müşteri sayısı", 5, 50, 10)

# API durumu
health = api_get("/health")
st.sidebar.success(f"API: {health['status']}, veritabanı: {health['database']}")

# En yüksek churn riskli müşteriler
st.subheader(f"En yüksek churn riskli {n} müşteri ({model})")
df = pd.DataFrame(api_get("/predictions", {"model": model, "limit": n}))
st.dataframe(df)

# Tahmin dağılımı
st.subheader("Tahmin dağılımı")
counts = pd.DataFrame(api_get("/predictions/summary", {"model": model}))
st.bar_chart(counts.set_index("predicted_label"))

# Model performansı
st.subheader("Model performansı (test seti)")
metrics = api_get("/metrics")
st.dataframe(pd.DataFrame(metrics).T)

# Tek müşteri sorgulama
st.subheader("Müşteri sorgula")
customer_id = st.text_input("Müşteri ID", value="5019-GQVCR")
if customer_id:
    result = api_get(f"/customers/{customer_id}")
    if result is None:
        st.warning("Bu ID'ye ait müşteri bulunamadı.")
    else:
        st.json(result)