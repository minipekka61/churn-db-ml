# Churn Tahmini: PostgreSQL + Makine Öğrenmesi Entegrasyonu

Bu proje, bir telekom müşteri veri setini PostgreSQL'e aktarır, modelin eğitim verisini doğrudan veritabanından SQL `JOIN` ile çeker, iki sınıflandırma modeli (Logistic Regression ve Random Forest) ile müşteri kaybını (churn) tahmin eder ve tahminleri tekrar veritabanındaki `predictions` tablosuna yazar. Sonuçlar Streamlit arayüzünde veritabanından okunarak gösterilir.

Veri seti: IBM Telco Customer Churn (genişletilmiş sürüm, 7043 müşteri, 50 kolon), 
Kaggle: https://www.kaggle.com/datasets/rhonarosecortez/telco-customer-churn Rhona Rose Cortez

## Gereksinimler
- Docker Desktop (sürüm: 29.8.0, build 88096ef)
- Docker Compose (sürüm: v5.5.1)
- Python (sürüm: 3.13.2)
- Git

## Kurulum
1. Depoyu klonlayın:
   ```bash
   git clone https://github.com/<kullanici_adi>/churn-db-ml.git
   cd churn-db-ml
   ```
2. Veri setini Kaggle'dan indirip CSV dosyasını `data/` klasörüne koyun. Dosya adı: `TelcoCustomerChurn.csv`. `src/load_data.py` içindeki `CSV_PATH` değişkeni bu adla aynı olmalıdır. (CSV, `.gitignore` nedeniyle depoda yer almaz.)
3. PostgreSQL (16) ve pgAdmin'i başlatın:
   ```bash
   docker compose up -d
   ```
   Veritabanı ilk kez oluşurken `sql/01_schema.sql` otomatik çalışır ve 6 tabloyu oluşturur.
4. Python ortamını kurun:
   ```bash
   python -m venv venv
   venv\Scripts\activate          # Windows
   source venv/bin/activate       # Mac/Linux
   pip install -r requirements.txt
   ```
5. Şemayı elle uygulamak isterseniz (tabloları sıfırlar):
   ```powershell
   # Windows PowerShell
   Get-Content sql/01_schema.sql | docker exec -i churn_postgres psql -U churn_user -d churn_db
   ```
   ```bash
   # Mac/Linux
   docker exec -i churn_postgres psql -U churn_user -d churn_db < sql/01_schema.sql
   ```
6. CSV'yi veritabanına bir kez yükleyin:
   ```bash
   python src/load_data.py
   ```
   Beklenen çıktı: `Yukleme tamam: 7043 musteri, ...`
7. Modelleri eğitin ve tahminleri veritabanına yazın:
   ```bash
   python src/train_model.py
   ```
   Her çalıştırmada `predictions` tablosu sıfırlanır ve 2818 tahmin (2 model x 1409 test müşterisi) yazılır.
8. Arayüzü açın:
   ```bash
   streamlit run src/app.py
   ```
   Tarayıcıda: http://localhost:8501

## Bağlantı bilgileri
| Servis | Adres | Kullanıcı / Şifre |
|---|---|---|
| PostgreSQL | `localhost:5432`, veritabanı `churn_db` | `churn_user` / `churn_pass` |
| pgAdmin | http://localhost:8080 | `admin@example.com` / `admin` |
| Streamlit | http://localhost:8501 | - |

pgAdmin'de sunucu eklerken Host olarak `db` yazın (pgAdmin de Docker ağı içinde çalışır).

## Proje yapısı
```
churn-db-ml/
├── docker-compose.yml     # PostgreSQL 16 ve pgAdmin konteynerleri
├── requirements.txt       # Python bağımlılıkları
├── data/                  # Kaggle CSV dosyası (depoya dahil değil)
├── sql/
│   └── 01_schema.sql      # 6 tablonun şeması, anahtarlar ve indeksler
├── src/
│   ├── test_connection.py # Python - PostgreSQL bağlantı testi
│   ├── explore.py         # CSV'nin ilk incelemesi
│   ├── load_data.py       # CSV'yi tabloları bölerek veritabanına yükler (tek seferlik)
│   ├── fetch_data.py      # Model verisini SQL JOIN ile veritabanından çeker
│   ├── preprocess.py      # Eksik değer, One-Hot Encoding, ölçekleme, train/test ayırma
│   ├── train_model.py     # Model eğitimi, metrikler, tahminleri DB'ye yazma
│   └── app.py             # Streamlit arayüzü
└── docs/                  # Mimari diyagram (.drawio ve .png)
```

## Veritabanı tasarımı
| Tablo | İçerik |
|---|---|
| `locations` | Posta koduna bağlı konum bilgileri (şehir, enlem, nüfus) |
| `customers` | Müşterinin demografik bilgileri ve tenure |
| `services` | Telefon, internet ve streaming hizmetleri |
| `contracts` | Sözleşme, ödeme, ücretler ve hedef değişken (`churn_label`) |
| `churn_details` | Churn skoru, CLTV, memnuniyet, ayrılma sebebi. Veri sızıntısını önlemek için modelden izole tutulur |
| `predictions` | Modellerin ürettiği etiket ve churn olasılığı |

## Veri akışı
1. CSV, `load_data.py` ile bir kez PostgreSQL'e yüklenir.
2. `fetch_data.py` ile `customers`, `services` ve `contracts` tabloları `JOIN` edilerek veri çekilir (CSV kullanılmaz).
3. `preprocess.py`: eksik değerler "No Offer" / "No Internet" olarak doldurulur, kategorik kolonlar One-Hot Encoding ile sayıya çevrilir, sayısal kolonlar ölçeklenir. Eğitim/test oranı %80/%20'dir (stratified, `random_state=42`).
4. Modeller eğitilir, tahminler `predictions` tablosuna yazılır.
5. Streamlit, tahminleri tablodan okuyup gösterir.

## Sonuçlar
Test seti: 1409 müşteri (374 churn, 1035 kalan). Aşağıdaki değerler churn sınıfı (1) içindir.

| Model | Precision | Recall | F1 | Accuracy |
|---|---|---|---|---|
| Logistic Regression | 0.75 | 0.67 | 0.71 | 0.85 |
| Random Forest | 0.76 | 0.60 | 0.67 | 0.84 |

Veri yapısı etkisi (`EXPLAIN ANALYZE`):
- İndeksli sorgu 0.034 ms, indeksiz sorgu 0.220 ms
- 3 tablonun `JOIN` ile okunması 8.952 ms, tek geniş tablodan okuma 0.622 ms

## Sınırlılıklar
- Veri sadece Kaggle'daki IBM Telco Customer Churn veri setinden alınmıştır. Farklı şirketler veya ülkeler için sonuç vermeyebilir.
- Veri seti yalnızca belirli bir dönemden olduğu için zamana bağlı değişimler incelenmemiştir. Modeller de gerçek zamanlı olarak güncellenmemektedir.
- Model testi için veriler yalnızca bir kez %80/%20 olarak ayrılmıştır. Çapraz doğrulama yapılmadığı için sonuçlar değişebilir.
- Logistic Regression katsayıları churn için neden-sonuç ilişkisi göstermez, sadece değişkenler arasındaki ilişkileri ifade eder.
- Modeller için kapsamlı hiperparametre denemesi yapılmamıştır.
- Streamlit arayüzü `predictions` tablosundaki sonuçları gösterir. Yeni müşteri verisi girilerek anlık tahmin yapılmamaktadır.
- Docker'daki PostgreSQL ve pgAdmin servislerinde örnek kullanıcı adı ve şifre kullanılmıştır. Gerçek bir kullanım için güvenli şifreler ve erişim kontrolleri eklenmelidir.
- Performans ölçümleri bu bilgisayar ve Docker ortamında yapılmıştır. Farklı bilgisayar veya veri boyutlarında hız değişebilir.