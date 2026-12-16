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


def api_post(path, payload):
    """API'ye POST isteği atar. (durum kodu, JSON cevap) döndürür."""
    try:
        response = requests.post(f"{API_URL}{path}", json=payload, timeout=10)
    except requests.exceptions.ConnectionError:
        return None, {"error": f"API'ye ulaşılamıyor ({API_URL}). API çalışıyor mu?"}
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, {"error": response.text}


# Kenar çubuğu
model = st.sidebar.selectbox("Model", ["logistic_regression", "random_forest"])
n = st.sidebar.slider("Gösterilecek müşteri sayısı", 5, 50, 10)

# API durumu
health = api_get("/health")
st.sidebar.success(f"API: {health['status']}, veritabanı: {health['database']}")

tab_panel, tab_add = st.tabs(["📊 Tahmin Paneli", "➕ Yeni Müşteri Ekle"])

with tab_panel:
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
    customer_id = st.text_input("Müşteri ID", value=st.session_state.get("last_added", "5019-GQVCR"))
    if customer_id:
        result = api_get(f"/customers/{customer_id}")
        if result is None:
            st.warning("Bu ID'ye ait müşteri bulunamadı.")
        else:
            st.json(result)

with tab_add:
    st.subheader("Yeni müşteri ekle")
    st.caption("Form, API'ye POST /customers isteği gönderir; API kaydı customers, services ve "
               "contracts tablolarına tek transaction ile yazar.")

    locs = api_get("/locations") or []
    loc_labels = [f"{l['city']} ({l['zip_code']})" for l in locs]
    default_loc = next((i for i, l in enumerate(locs) if l["city"] == "Los Angeles"), 0)

    with st.form("new_customer", clear_on_submit=False):
        st.markdown("**Müşteri bilgileri**")
        c1, c2, c3 = st.columns(3)
        customer_id_new = c1.text_input("Müşteri ID (boşsa otomatik)", placeholder="1234-ABCDE")
        gender = c2.selectbox("Cinsiyet", ["Female", "Male"])
        age = c3.number_input("Yaş", 18, 120, 35)
        married = c1.selectbox("Evli mi?", ["No", "Yes"])
        n_dep = c2.number_input("Bakmakla yükümlü kişi sayısı", 0, 20, 0)
        n_ref = c3.number_input("Tavsiye ettiği kişi sayısı", 0, 50, 0)
        tenure = c1.number_input("Abonelik süresi (ay)", 0, 120, 12)
        loc_idx = c2.selectbox("Şehir (posta kodu)", range(len(locs)), index=default_loc,
                               format_func=lambda i: loc_labels[i]) if locs else None

        st.markdown("**Hizmetler**")
        s1, s2, s3 = st.columns(3)
        phone = s1.selectbox("Telefon hizmeti", ["Yes", "No"])
        multi = s2.selectbox("Birden fazla hat", ["No", "Yes"])
        ld = s3.number_input("Aylık ort. uzak mesafe ücreti", 0.0, 1000.0, 10.0, step=0.5)
        internet = s1.selectbox("İnternet hizmeti", ["Yes", "No"])
        itype = s2.selectbox("İnternet tipi", ["Fiber Optic", "DSL", "Cable"])
        gb = s3.number_input("Aylık ort. indirme (GB)", 0.0, 10000.0, 20.0, step=1.0)
        extras = st.multiselect(
            "Ek hizmetler (internet varsa)",
            ["online_security", "online_backup", "device_protection_plan", "premium_tech_support",
             "streaming_tv", "streaming_movies", "streaming_music", "unlimited_data"],
            default=["unlimited_data"])

        st.markdown("**Sözleşme ve ödeme**")
        k1, k2, k3 = st.columns(3)
        contract = k1.selectbox("Sözleşme tipi", ["Month-to-Month", "One Year", "Two Year"])
        offer = k2.selectbox("Kampanya", ["Yok", "Offer A", "Offer B", "Offer C", "Offer D", "Offer E"])
        payment = k3.selectbox("Ödeme yöntemi", ["Bank Withdrawal", "Credit Card", "Mailed Check"])
        paperless = k1.selectbox("Kağıtsız fatura", ["Yes", "No"])
        monthly = k2.number_input("Aylık ücret", 0.01, 1000.0, 70.0, step=0.5)
        refunds = k3.number_input("Toplam iade", 0.0, 100000.0, 0.0, step=1.0)
        churn = k1.selectbox("Gerçek durum: müşteri ayrıldı mı?", ["No", "Yes"])

        submitted = st.form_submit_button("Müşteriyi kaydet", type="primary")

    if submitted:
        payload = {
            "gender": gender, "age": int(age), "married": married,
            "number_of_dependents": int(n_dep), "number_of_referrals": int(n_ref),
            "tenure_months": int(tenure),
            "zip_code": locs[loc_idx]["zip_code"] if locs else None,
            "phone_service": phone, "multiple_lines": multi,
            "avg_monthly_long_distance_charges": ld,
            "internet_service": internet, "internet_type": itype,
            "avg_monthly_gb_download": gb,
            "contract_type": contract, "paperless_billing": paperless,
            "payment_method": payment, "monthly_charge": monthly,
            "total_refunds": refunds, "churn_label": churn,
        }
        for e in ["online_security", "online_backup", "device_protection_plan", "premium_tech_support",
                  "streaming_tv", "streaming_movies", "streaming_music", "unlimited_data"]:
            payload[e] = "Yes" if e in extras else "No"
        if offer != "Yok":
            payload["offer"] = offer
        if customer_id_new.strip():
            payload["customer_id"] = customer_id_new.strip().upper()

        status, body = api_post("/customers", payload)
        if status == 201:
            st.session_state["last_added"] = body["customer_id"]
            st.success(f"Müşteri kaydedildi: {body['customer_id']} (veritabanına yazıldı)")
            st.json(body)
            st.info("Kaydı 'Tahmin Paneli' sekmesindeki 'Müşteri sorgula' kısmında görebilirsiniz. "
                    "Bu müşteri, train_model.py bir sonraki çalıştırıldığında eğitim verisine dahil olur.")
        elif status in (400, 409):
            st.error(body.get("error", "Geçersiz veri"))
            for d in body.get("details", []):
                st.write(f"- {d}")
        else:
            st.error(f"API hata verdi ({status}): {body}")
