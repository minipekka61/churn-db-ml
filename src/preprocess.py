import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from fetch_data import load_from_db


def prepare_data():
    df = load_from_db()

    # 1) Eksik değerler: NULL "hizmet yok" anlamına geliyor, kategori olarak adlandırıyoruz
    df["offer"] = df["offer"].fillna("No Offer")
    df["internet_type"] = df["internet_type"].fillna("No Internet")

    # 2) Bilgi taşımayan kolon (tüm satırlarda aynı değer)
    df = df.drop(columns=["quarter"])

    # 3) Hedef değişken: Yes -> 1, No -> 0. customer_id modele girmez, sonuçları DB'ye yazarken lazım
    y = (df["churn_label"] == "Yes").astype(int)
    ids = df["customer_id"]
    X = df.drop(columns=["customer_id", "churn_label"])

    # 4) Eğitim/test ayırma (%80/%20). stratify: iki sette de churn oranı aynı kalsın
    X_train, X_test, y_train, y_test, ids_train, ids_test = train_test_split(
        X, y, ids, test_size=0.2, stratify=y, random_state=42
    )

    # 5) Kategorik kolonları sayıya çevirme (One-Hot Encoding)
    num_cols = X.select_dtypes(include="number").columns
    cat_cols = X.columns.difference(num_cols)
    X_train = pd.get_dummies(X_train, columns=cat_cols, drop_first=True, dtype=int)
    X_test = pd.get_dummies(X_test, columns=cat_cols, drop_first=True, dtype=int)
    X_test = X_test.reindex(columns=X_train.columns, fill_value=0)

    # 6) Ölçekleme: sadece eğitim verisine fit edilir, test verisine uygulanır
    scaler = StandardScaler()
    X_train[num_cols] = scaler.fit_transform(X_train[num_cols])
    X_test[num_cols] = scaler.transform(X_test[num_cols])

    return X_train, X_test, y_train, y_test, ids_train, ids_test


if __name__ == "__main__":
    X_train, X_test, y_train, y_test, ids_train, ids_test = prepare_data()
    print("X_train:", X_train.shape, "X_test:", X_test.shape)
    print("Train churn orani:", round(y_train.mean(), 3))
    print("Test churn orani:", round(y_test.mean(), 3))
    print("Eksik deger var mi:", X_train.isna().any().any())