# Proje 6 — Video Akışı ve İşleme Uygulaması

Gerçek zamanlı video akışını yöneten, akıştan örneklenen kareleri **AWS
Rekognition** ile analiz edip (nesne tanıma / etiketleme) sonuçları
**PostgreSQL**'e yazan ve canlı olarak arayüze yansıtan bir uygulama.

## Kullanılan teknolojiler

| Katman | Seçim | Neden |
|---|---|---|
| **Backend dili** | Python (FastAPI) | İstenen dillerden biri; async desteği WebRTC ve AWS çağrıları için ideal |
| **Video akışı** | **WebRTC** (aiortc) | RTMP'ye göre tarayıcıdan eklenti gerektirmeden, düşük gecikmeli, çift yönlü akış sağlar |
| **Video işleme** | **AWS Rekognition** (`detect_labels`) | Karelerde nesne tanıma ve etiketleme |
| **Veritabanı** | **PostgreSQL** (SQLAlchemy 2.0) | Oturumlar ve tespit sonuçları |
| **Bulut** | **AWS**: Kinesis Video Streams + Rekognition | KVS akış yönetimi + Rekognition analizi |

> **Video akışı teknolojisi neden WebRTC?** Proje "RTMP veya WebRTC'den birini
> mutlaka seç" diyordu. WebRTC tercih edildi çünkü tarayıcıdaki webcam'i ek
> yazılım olmadan doğrudan sunucuya akıtabiliyor, gecikmesi RTMP'ye göre çok
> daha düşük ve sunucu→istemci geri kanalı (DataChannel) sayesinde Rekognition
> etiketlerini anlık geri gönderebiliyoruz.

## Mimari — istek nasıl akıyor?

```
 Tarayıcı (webcam)                      FastAPI Backend (Python)              AWS
 ─────────────────                      ────────────────────────             ───
  getUserMedia
       │  1) SDP teklifi (offer) + DataChannel
       ├──────────────────────────────►  /api/webrtc/offer
       │                                      │ 2) KVS akışını hazırla ─────► Kinesis Video Streams
       │                                      │ 3) PostgreSQL'de oturum aç
       │  4) SDP cevabı (answer)              │
       ◄──────────────────────────────┤
       │  5) WebRTC video akışı (kareler)     │
       ├──────────────────────────────►  RTCPeerConnection.track
       │                                      │ 6) her ~2 sn'de bir kare → JPEG
       │                                      │ 7) detect_labels ──────────► Rekognition
       │                                      │ 8) etiketleri PostgreSQL'e yaz
       │  9) etiketler (DataChannel ile anlık)│
       ◄──────────────────────────────┤
   Canlı etiket katmanı + özet barlar
```

Elde edilen çıktılar:
- **Gerçek zamanlı video akışı yönetimi** → WebRTC bağlantısı + oturum tablosu.
- **Video üzerinden analiz (nesne tanıma, etiketleme)** → Rekognition `detect_labels`.
- **Bulut tabanlı video işleme** → AWS Rekognition + Kinesis Video Streams.

## Proje yapısı

```
video-stream-app/
├── app/
│   ├── main.py              # FastAPI uygulaması, açılış/kapanış, rotalar
│   ├── config.py            # .env'den ayarlar
│   ├── database.py          # PostgreSQL bağlantısı (SQLAlchemy)
│   ├── models.py            # Tablolar: stream_sessions, detection_results
│   ├── schemas.py           # Pydantic istek/yanıt şemaları
│   ├── aws/
│   │   ├── rekognition.py   # detect_labels sarmalayıcı
│   │   └── kinesis_video.py # KVS akış yönetimi
│   ├── webrtc/
│   │   └── signaling.py     # WebRTC + canlı kare işleme döngüsü
│   └── routers/
│       ├── webrtc.py        # POST /api/webrtc/offer
│       ├── streams.py       # oturumlar + KVS uç noktaları
│       └── detections.py    # tespit sorgulama + özet
├── frontend/                # Arayüz (HTML/CSS/JS) — kurulum gerektirmez
├── scripts/init_db.sql      # şema referansı (tablolar otomatik oluşur)
├── docker-compose.yml       # yerel PostgreSQL
├── requirements.txt
└── .env.example
```

---

## Çalıştırma

### Ön koşullar
- Python 3.10+
- Docker (PostgreSQL için — istemezseniz kendi PostgreSQL'inizi de kullanabilirsiniz)
- (Gerçek AWS için) Rekognition ve Kinesis Video erişimi olan bir AWS hesabı

### 1) Bağımlılıkları kur

```bash
cd video-stream-app
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> **Not (WebRTC):** `aiortc` arka planda FFmpeg/PyAV kullanır. Linux'ta sorun
> çıkarsa `sudo apt install ffmpeg libavdevice-dev` kurmak yeterlidir.
> macOS'te `brew install ffmpeg`.

### 2) PostgreSQL'i başlat

```bash
docker compose up -d
```

Bu komut `localhost:5432` üzerinde `videodb` veritabanını (`video` / `video`)
ayağa kaldırır. Tablolar uygulama ilk açıldığında **otomatik** oluşturulur.

### 3) Ortam değişkenlerini ayarla

```bash
cp .env.example .env
```

`.env` içinde önemli olanlar:
- `DATABASE_URL` → Docker kullanıyorsanız hazır.
- `AWS_REGION` → Rekognition + KVS'in açık olduğu bölge.
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` → ya buraya yazın ya da
  `aws configure` ile tanımlayın.
- `MOCK_AWS=true` → **AWS hesabınız yoksa** bunu yapın; uygulama gerçek AWS
  çağrısı yapmaz, sahte etiketler üretir. Akışı ve arayüzü ücretsiz test
  etmek için birebir.

### 4) Uygulamayı çalıştır

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Sonra tarayıcıdan: **http://localhost:8000**

- Bir oturum adı yazın → **"Yayını başlat"** → kamera iznini verin.
- Sol panelde canlı görüntü + "YAYINDA" tally ışığı yanar.
- Sağ panele her ~2 saniyede bir Rekognition etiketleri düşer.
- Alttaki özet barları en sık görülen nesneleri güven skorlarıyla gösterir.

> **Önemli (kamera izni):** Tarayıcılar webcam erişimine yalnızca `localhost`
> veya HTTPS üzerinde izin verir. Yerelde `localhost` sorunsuz çalışır; başka
> bir makineden bağlanacaksanız HTTPS (örn. ters proxy + sertifika) gerekir.

### 5) API'yi keşfet

FastAPI otomatik dokümantasyonu: **http://localhost:8000/docs**

Başlıca uç noktalar:
- `GET  /api/health` — servis durumu
- `POST /api/webrtc/offer` — WebRTC sinyalleşmesi
- `GET  /api/streams` — tüm akış oturumları
- `GET  /api/streams/kvs/list` — AWS KVS akışları
- `GET  /api/detections/session/{id}` — bir oturumun tespitleri
- `GET  /api/detections/session/{id}/summary` — etiket özeti

---

## AWS tarafında gerekenler (gerçek modda)

`MOCK_AWS=false` ile çalıştırırken AWS kullanıcınızın şu izinlere ihtiyacı var:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "rekognition:DetectLabels",
        "kinesisvideo:CreateStream",
        "kinesisvideo:DescribeStream",
        "kinesisvideo:ListStreams",
        "kinesisvideo:GetDataEndpoint"
      ],
      "Resource": "*"
    }
  ]
}
```

Kinesis Video akışı uygulama ilk oturumda **otomatik oluşturulur**
(`.env`'deki `KVS_STREAM_NAME` adıyla).

## Sık karşılaşılan sorunlar

| Belirti | Çözüm |
|---|---|
| `could not connect to server` (DB) | `docker compose up -d` çalışıyor mu? `DATABASE_URL` doğru mu? |
| Kamera açılmıyor | `localhost` veya HTTPS üzerinden mi giriyorsunuz? Tarayıcı iznini verdiniz mi? |
| `NoCredentialsError` | `aws configure` yapın veya `.env`'e anahtarları girin; ya da `MOCK_AWS=true`. |
| `aiortc` kurulmuyor | FFmpeg/PyAV bağımlılıklarını kurun (yukarıdaki not). |
| Etiket gelmiyor ama bağlantı kuruldu | Sahnede tanınabilir nesneler olmalı; `REKOGNITION_MIN_CONFIDENCE` değerini düşürmeyi deneyin. |
