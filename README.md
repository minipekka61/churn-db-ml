# Churn Tahmini: PostgreSQL + Flask API + Makine Öğrenmesi Entegrasyonu

Bu proje, bir telekom müşteri veri setini PostgreSQL'e aktarır, modelin eğitim verisini doğrudan veritabanından SQL `JOIN` ile çeker, iki sınıflandırma modeli (Logistic Regression ve Random Forest) ile müşteri kaybını (churn) tahmin eder ve tahminleri tekrar veritabanındaki `predictions` tablosuna yazar. Tahminler bir Flask REST API ile sunulur (Swagger ve Postman ile denenebilir), Streamlit arayüzü bu API'yi kullanır. Arayüzdeki form ile yeni müşteri eklenebilir; kayıt API üzerinden doğrudan veritabanına yazılır. Tüm sistem Docker Compose ile ayağa kalkar.

Veri seti: IBM Telco Customer Churn (genişletilmiş sürüm, 7043 müşteri, 50 kolon),
Kaggle: https://www.kaggle.com/datasets/rhonarosecortez/telco-customer-churn Rhona Rose Cortez

## Mimari

![Mimari diyagram](docs/mimari_diyagram.png)

Zincir: **Tarayıcı → Streamlit (8501) → Flask API (5000) → PostgreSQL (5432)**. ML işi (`load_data.py`, `train_model.py`) veritabanından okur ve tahminleri tekrar veritabanına yazar (iki yönlü akış). Sistem tek makinede, Docker ağı içinde çalışır.

![İş akışı](docs/is_akisi.png)

İş akışı diyagramı üç bölümden oluşur: (A) veri yükleme ve model eğitimi, (B) kullanıcının tahminleri sorgulaması, (C) arayüzdeki form ile yeni müşteri eklenmesi (`POST /customers` → doğrulama → tek transaction ile `customers`, `services`, `contracts` tablolarına INSERT).

Diyagram kaynakları: `docs/mimari_diyagram.drawio`, `docs/is_akisi.drawio` (draw.io ile düzenlenebilir).

## Gereksinimler

- Docker Desktop (sürüm: 29.8.0, build 88096ef)
- Docker Compose (sürüm: v5.5.1)
- Git
- Python 3.13.2 (yalnızca Docker kullanmadan yerelde çalıştırmak isterseniz)

## Kurulum (Docker ile, önerilen)

1. Depoyu klonlayın:
   ```bash
   git clone https://github.com/minipekka61/churn-db-ml.git
   cd churn-db-ml
   ```
2. Veri setini Kaggle'dan indirip CSV dosyasını `data/` klasörüne koyun. Dosya adı: `TelcoCustomerChurn.csv`. `src/load_data.py` içindeki `CSV_PATH` değişkeni bu adla aynı olmalıdır. (CSV, `.gitignore` nedeniyle depoda yer almaz. Konteynere `./data:/app/data` volume'u ile bağlanır.)
3. Tüm servisleri derleyip başlatın:
   ```bash
   docker compose up -d --build
   docker ps
   ```
   4 konteyner "Up" görünmelidir: `churn_postgres`, `churn_pgadmin`, `churn_api`, `churn_frontend`. Veritabanı ilk kez oluşurken `sql/01_schema.sql` otomatik çalışır ve 6 tabloyu oluşturur. API, PostgreSQL'in `healthcheck` kontrolü geçmeden başlamaz.
4. CSV'yi veritabanına bir kez yükleyin:
   ```bash
   docker compose run --rm api python src/load_data.py
   ```
   Beklenen çıktı: `Yukleme tamam: 7043 musteri, ...`
5. Modelleri eğitin ve tahminleri veritabanına yazın:
   ```bash
   docker compose run --rm api python src/train_model.py
   ```
   Her çalıştırmada `predictions` tablosu sıfırlanır ve 2818 tahmin (2 model x 1409 test müşterisi) yazılır.
6. Adresleri açın:
   - Streamlit arayüzü: http://localhost:8501
   - Flask API: http://localhost:5000/health
   - Swagger arayüzü: http://localhost:5000/apidocs
   - pgAdmin: http://localhost:8080

Durdurmak için `docker compose stop`. `docker compose down -v` veritabanı verisini de siler, kullanırsanız 4. ve 5. adımları tekrarlayın.

### Şemayı elle uygulamak isterseniz (tabloları sıfırlar)

```powershell
# Windows PowerShell
Get-Content sql/01_schema.sql | docker exec -i churn_postgres psql -U churn_user -d churn_db
```

```bash
# Mac/Linux
docker exec -i churn_postgres psql -U churn_user -d churn_db < sql/01_schema.sql
```

### Docker olmadan yerelde çalıştırma (geliştirme)

PostgreSQL için `docker compose up -d db` yeterlidir.

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac/Linux
pip install -r requirements.txt
python src/load_data.py
python src/train_model.py
python src/api.py              # bir terminalde
streamlit run src/app.py       # ikinci terminalde
```

Bağlantı adresleri ortam değişkenlerinden okunur. Tanımlı değilse yerel varsayılanlar kullanılır: `DATABASE_URL` (varsayılan `localhost:5432`) ve `API_URL` (varsayılan `http://localhost:5000`). Docker'da bunlar compose dosyasında `db` ve `api` servis adlarıyla tanımlıdır.

## API

| Endpoint                          | Açıklama                                                                                                                      |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `GET /health`                     | API ve veritabanı durumu                                                                                                      |
| `GET /predictions?model=&limit=`  | Seçilen modelde churn olasılığı en yüksek müşteriler                                                                          |
| `GET /predictions/summary?model=` | Yes/No tahmin dağılımı                                                                                                        |
| `GET /customers/<id>`             | Müşteri bilgisi ve iki modelin tahmini (olmayan ID için 404)                                                                  |
| `GET /metrics`                    | Modellerin precision, recall, F1 ve accuracy değerleri (`predictions` ve `contracts` JOIN edilerek veritabanından hesaplanır) |
| `POST /customers`                 | Yeni müşteri ekler: `customers`, `services` ve `contracts` tablolarına tek transaction ile yazar (201 / 400 / 409)            |
| `GET /locations`                  | Posta kodu ve şehir listesi (ekleme formundaki şehir seçimi için)                                                             |

`model` değeri `logistic_regression` veya `random_forest` olmalıdır. Geçersiz model veya `limit` için 400 döner.

- **Swagger:** http://localhost:5000/apidocs (her endpoint "Try it out" ile denenebilir)
- **Postman:** `docs/Churn API.postman_collection.json` dosyasını Postman'de Import edin (9 istek, hata örnekleri dahil)

### Veri ekleme (`POST /customers`)

Streamlit'teki **"➕ Yeni Müşteri Ekle"** sekmesi bu endpoint'i kullanır. Örnek istek:

```bash
curl -X POST http://localhost:5000/customers -H "Content-Type: application/json" -d '{
  "gender": "Female", "age": 34, "married": "Yes", "number_of_dependents": 1,
  "number_of_referrals": 2, "tenure_months": 12, "zip_code": 90001,
  "phone_service": "Yes", "avg_monthly_long_distance_charges": 12.5,
  "internet_service": "Yes", "internet_type": "Fiber Optic", "avg_monthly_gb_download": 20,
  "unlimited_data": "Yes", "contract_type": "Month-to-Month", "paperless_billing": "Yes",
  "payment_method": "Credit Card", "monthly_charge": 89.9, "churn_label": "No"
}'
```

- `customer_id` gönderilmezse veri setindeki biçimde (`1234-ABCDE`) otomatik üretilir. Aynı ID tekrar gönderilirse **409** döner.
- Zorunlu alan eksikse, seçenek dışı bir değer (ör. `gender: "X"`) ya da aralık dışı bir sayı gönderilirse **400** ile hata listesi döner. `zip_code` değeri `locations` tablosunda olmalıdır.
- Türetilen alanlar veri setindeki kurallarla API tarafında hesaplanır: `under_30` (yaş < 30), `senior_citizen` (yaş ≥ 65), `dependents`, `referred_a_friend`, `total_long_distance_charges` (aylık uzak mesafe × ay), `total_revenue`. `total_charges` boşsa aylık ücret × ay alınır.
- Telefon hizmeti yoksa hat ve uzak mesafe alanları, internet yoksa internet tipi ve ek hizmetler veri setindeki gibi `No` / 0 / `NULL` yapılır.
- Eklenen müşterinin henüz tahmini yoktur (`predictions: []`). `train_model.py` tekrar çalıştırıldığında eğitim verisine dahil olur.

## Bağlantı bilgileri

| Servis     | Adres                                   | Kullanıcı / Şifre             |
| ---------- | --------------------------------------- | ----------------------------- |
| PostgreSQL | `localhost:5432`, veritabanı `churn_db` | `churn_user` / `churn_pass`   |
| pgAdmin    | http://localhost:8080                   | `admin@example.com` / `admin` |
| Flask API  | http://localhost:5000                   | -                             |
| Streamlit  | http://localhost:8501                   | -                             |

pgAdmin'de sunucu eklerken Host olarak `db` yazın (pgAdmin de Docker ağı içinde çalışır).

## Proje yapısı

```
churn-db-ml/
├── Dockerfile             # API ve frontend için ortak imaj (python:3.13-slim)
├── docker-compose.yml     # db, pgadmin, api, frontend servisleri
├── .dockerignore
├── requirements.txt       # Python bağımlılıkları
├── data/                  # Kaggle CSV dosyası (depoya dahil değil)
├── sql/
│   └── 01_schema.sql      # 6 tablonun şeması, anahtarlar ve indeksler
├── src/
│   ├── db.py              # Veritabanı bağlantısı (DATABASE_URL ortam değişkeni)
│   ├── api.py             # Flask REST API + Swagger
│   ├── app.py             # Streamlit arayüzü: tahmin paneli + müşteri ekleme formu (API üzerinden)
│   ├── load_data.py       # CSV'yi tablolara bölerek veritabanına yükler (tek seferlik)
│   ├── fetch_data.py      # Model verisini SQL JOIN ile veritabanından çeker
│   ├── preprocess.py      # Eksik değer, One-Hot Encoding, ölçekleme, train/test ayırma
│   ├── train_model.py     # Model eğitimi, metrikler, tahminleri DB'ye yazma
│   ├── explore.py         # CSV'nin ilk incelemesi
│   └── test_connection.py # Python - PostgreSQL bağlantı testi
└── docs/
    ├── mimari_diyagram.drawio / .png
    ├── is_akisi.drawio / .png
    └── Churn API.postman_collection.json
```

## Veritabanı tasarımı

| Tablo           | İçerik                                                                                              |
| --------------- | --------------------------------------------------------------------------------------------------- |
| `locations`     | Posta koduna bağlı konum bilgileri (şehir, enlem, nüfus)                                            |
| `customers`     | Müşterinin demografik bilgileri ve tenure                                                           |
| `services`      | Telefon, internet ve streaming hizmetleri                                                           |
| `contracts`     | Sözleşme, ödeme, ücretler ve hedef değişken (`churn_label`)                                         |
| `churn_details` | Churn skoru, CLTV, memnuniyet, ayrılma sebebi. Veri sızıntısını önlemek için modelden izole tutulur |
| `predictions`   | Modellerin ürettiği etiket ve churn olasılığı                                                       |

## Veri akışı

1. CSV, `load_data.py` ile bir kez PostgreSQL'e yüklenir.
2. `fetch_data.py` ile `customers`, `services` ve `contracts` tabloları `JOIN` edilerek veri çekilir (CSV kullanılmaz).
3. `preprocess.py`: eksik değerler "No Offer" / "No Internet" olarak doldurulur, kategorik kolonlar One-Hot Encoding ile sayıya çevrilir, sayısal kolonlar ölçeklenir. Eğitim/test oranı %80/%20'dir (stratified, `random_state=42`).
4. Modeller eğitilir, tahminler `predictions` tablosuna yazılır.
5. Flask API, tahminleri ve metrikleri veritabanından okuyup JSON olarak sunar.
6. Streamlit, API'ye HTTP isteği atarak sonuçları gösterir (veritabanına doğrudan bağlanmaz).
7. Yeni müşteri formu `POST /customers` isteği gönderir; API veriyi doğrulayıp `customers`, `services` ve `contracts` tablolarına tek transaction ile yazar.

## Sonuçlar

Test seti: 1409 müşteri (374 churn, 1035 kalan). Aşağıdaki değerler churn sınıfı (1) içindir.

| Model               | Precision | Recall | F1   | Accuracy |
| ------------------- | --------- | ------ | ---- | -------- |
| Logistic Regression | 0.75      | 0.67   | 0.71 | 0.85     |
| Random Forest       | 0.76      | 0.60   | 0.67 | 0.84     |

Aynı değerler `GET /metrics` ile veritabanından da hesaplanır (3 haneli: LR 0.752 / 0.674 / 0.711 / 0.855, RF 0.757 / 0.599 / 0.669 / 0.842).

Veri yapısı etkisi (`EXPLAIN ANALYZE`):

- İndeksli sorgu 0.034 ms, indeksiz sorgu 0.220 ms
- 3 tablonun `JOIN` ile okunması 8.952 ms, tek geniş tablodan okuma 0.622 ms

## Sınırlılıklar

- Veri sadece Kaggle'daki IBM Telco Customer Churn veri setinden alınmıştır. Farklı şirketler veya ülkeler için sonuç vermeyebilir.
- Veri seti yalnızca belirli bir dönemden olduğu için zamana bağlı değişimler incelenmemiştir. Modeller de gerçek zamanlı olarak güncellenmemektedir.
- Model testi için veriler yalnızca bir kez %80/%20 olarak ayrılmıştır. Çapraz doğrulama yapılmadığı için sonuçlar değişebilir.
- Logistic Regression katsayıları churn için neden-sonuç ilişkisi göstermez, sadece değişkenler arasındaki ilişkileri ifade eder.
- Modeller için kapsamlı hiperparametre denemesi yapılmamıştır.
- API ve Streamlit arayüzü `predictions` tablosundaki hazır sonuçları gösterir. Arayüzden yeni müşteri eklenebilir, ancak eklenen müşteri için anlık tahmin üretilmez; tahmin için modelin yeniden çalıştırılması gerekir. Eğitim ve tahmin yazma işlemi toplu (batch) olarak komut satırından çalıştırılır.
- Bağlantı adresleri artık ortam değişkenlerinden okunmaktadır, ancak `docker-compose.yml` içinde PostgreSQL ve pgAdmin için örnek kullanıcı adı ve şifre hâlâ açık yazılıdır. Gerçek bir kullanım için güvenli şifreler, `.env` veya gizli anahtar yönetimi ve erişim kontrolleri eklenmelidir.
- API'de kimlik doğrulama (authentication) yoktur, tüm endpoint'ler açıktır.
- Performans ölçümleri bu bilgisayar ve Docker ortamında yapılmıştır. Farklı bilgisayar veya veri boyutlarında hız değişebilir.
