import pandas as pd

df = pd.read_csv("data/TelcoCustomerChurn.csv")
print(df.shape)
print(df.dtypes)
print(df.head())
print(df.columns.tolist())
print(df["ChurnLabel"].value_counts())