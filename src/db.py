import os
from sqlalchemy import create_engine

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db",
)

engine = create_engine(DATABASE_URL)