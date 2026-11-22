import pandas as pd
from sqlalchemy import create_engine, text

CSV_PATH = "data/TelcoCustomerChurn.csv"
engine = create_engine("postgresql+psycopg2://churn_user:churn_pass@localhost:5432/churn_db")

df = pd.read_csv(CSV_PATH)

locations = df[["ZipCode", "City", "State", "Country", "Latitude", "Longitude", "Population"]] \
    .drop_duplicates(subset="ZipCode").copy()
locations.columns = ["zip_code", "city", "state", "country", "latitude", "longitude", "population"]

customers = df[["CustomerID", "Gender", "Age", "Under30", "SeniorCitizen", "Married",
                "Dependents", "NumberofDependents", "ZipCode", "ReferredaFriend",
                "Number_of_Referrals", "TenureinMonths", "Quarter"]].copy()
customers.columns = ["customer_id", "gender", "age", "under_30", "senior_citizen", "married",
                     "dependents", "number_of_dependents", "zip_code", "referred_a_friend",
                     "number_of_referrals", "tenure_months", "quarter"]

services = df[["CustomerID", "PhoneService", "AvgMonthlyLongDistanceCharges", "MultipleLines",
               "InternetService", "InternetType", "AvgMonthlyGBDownload", "OnlineSecurity",
               "OnlineBackup", "DeviceProtectionPlan", "PremiumTechSupport", "StreamingTV",
               "StreamingMovies", "StreamingMusic", "UnlimitedData"]].copy()
services.columns = ["customer_id", "phone_service", "avg_monthly_long_distance_charges",
                    "multiple_lines", "internet_service", "internet_type",
                    "avg_monthly_gb_download", "online_security", "online_backup",
                    "device_protection_plan", "premium_tech_support", "streaming_tv",
                    "streaming_movies", "streaming_music", "unlimited_data"]

contracts = df[["CustomerID", "Offer", "Contract", "PaperlessBilling", "PaymentMethod",
                "MonthlyCharge", "TotalCharges", "TotalRefunds", "TotalExtraDataCharges",
                "TotalLongDistanceCharges", "TotalRevenue", "ChurnLabel"]].copy()
contracts.columns = ["customer_id", "offer", "contract_type", "paperless_billing",
                     "payment_method", "monthly_charge", "total_charges", "total_refunds",
                     "total_extra_data_charges", "total_long_distance_charges",
                     "total_revenue", "churn_label"]

churn_details = df[["CustomerID", "CustomerStatus", "ChurnScore", "CLTV",
                    "SatisfactionScore", "ChurnCategory", "ChurnReason"]].copy()
churn_details.columns = ["customer_id", "customer_status", "churn_score", "cltv",
                         "satisfaction_score", "churn_category", "churn_reason"]

with engine.begin() as conn:
    conn.execute(text("TRUNCATE predictions, churn_details, contracts, services, customers, locations"))

# Sıra önemli: önce locations ve customers (diğerleri onlara bağlı)
locations.to_sql("locations", engine, if_exists="append", index=False)
customers.to_sql("customers", engine, if_exists="append", index=False)
services.to_sql("services", engine, if_exists="append", index=False)
contracts.to_sql("contracts", engine, if_exists="append", index=False)
churn_details.to_sql("churn_details", engine, if_exists="append", index=False)

print("Yukleme tamam:", len(customers), "musteri,", len(locations), "konum")