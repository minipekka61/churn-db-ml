import pandas as pd

df = pd.read_csv("data/TelcoCustomerChurn.csv")
print(df.shape)
print(df["ChurnLabel"].value_counts())