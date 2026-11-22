import pandas as pd
from sqlalchemy import create_engine

engine = create_engine("postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db")

QUERY = """
SELECT c.customer_id, c.gender, c.age, c.under_30, c.senior_citizen, c.married,
       c.dependents, c.number_of_dependents, c.referred_a_friend,
       c.number_of_referrals, c.tenure_months, c.quarter,
       s.phone_service, s.avg_monthly_long_distance_charges, s.multiple_lines,
       s.internet_service, s.internet_type, s.avg_monthly_gb_download,
       s.online_security, s.online_backup, s.device_protection_plan,
       s.premium_tech_support, s.streaming_tv, s.streaming_movies,
       s.streaming_music, s.unlimited_data,
       k.offer, k.contract_type, k.paperless_billing, k.payment_method,
       k.monthly_charge, k.total_charges, k.total_refunds,
       k.total_extra_data_charges, k.total_long_distance_charges,
       k.total_revenue, k.churn_label
FROM customers c
JOIN services s  ON s.customer_id = c.customer_id
JOIN contracts k ON k.customer_id = c.customer_id
"""

def load_from_db():
    return pd.read_sql(QUERY, engine)

if __name__ == "__main__":
    df = load_from_db()
    print(df.shape)
    print(df.isna().sum()[lambda x: x > 0])
    print(df["churn_label"].value_counts())