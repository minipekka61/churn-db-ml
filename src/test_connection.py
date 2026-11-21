from sqlalchemy import create_engine, text

engine = create_engine("postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db")

with engine.connect() as conn:
    print(conn.execute(text("SELECT 'Baglanti basarili'")).scalar())