import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

engine = create_engine("postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db")

st.title("Müşteri Kaybı (Churn) Tahmin Paneli")

# TODO 1: Model seçimi
model = st.sidebar.selectbox("Model", ["logistic_regression", "random_forest"])

# TODO 2: Gösterilecek müşteri sayısı
n = st.sidebar.slider("Gösterilecek müşteri sayısı", 5, 50, 10)

# TODO 3: En yüksek churn olasılığı olan müşteriler
query = text("""
    SELECT c.customer_id,
           c.gender,
           c.tenure_months,
           ct.monthly_charge,
           ct.contract_type,
           p.churn_probability,
           p.predicted_label
    FROM predictions p
    JOIN customers c  ON c.customer_id = p.customer_id
    JOIN contracts ct ON ct.customer_id = c.customer_id
    WHERE p.model_name = :model
    ORDER BY p.churn_probability DESC
    LIMIT :n
""")
df = pd.read_sql(query, engine, params={"model": model, "n": n})

# TODO 4: Tabloyu göster
st.subheader(f"En yüksek churn riskli {n} müşteri ({model})")
st.dataframe(df)

# TODO 5: Yes/No tahmin dağılımı
count_query = text("""
    SELECT predicted_label, COUNT(*) AS adet
    FROM predictions
    WHERE model_name = :model
    GROUP BY predicted_label
""")
counts = pd.read_sql(count_query, engine, params={"model": model})

st.subheader("Tahmin dağılımı")
st.bar_chart(counts.set_index("predicted_label"))