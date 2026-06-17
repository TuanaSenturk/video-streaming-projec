"""
Uygulama ayarları.

Tüm ayarlar ortam değişkenlerinden (.env dosyası) okunur. Böylece AWS anahtarları
ve veritabanı bilgileri kaynak koda gömülmez.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- PostgreSQL ---
    # Örn: postgresql+psycopg://video:video@localhost:5432/videodb
    database_url: str = "postgresql+psycopg://video:video@localhost:5432/videodb"

    # --- AWS ---
    aws_region: str = "eu-central-1"
    # Erişim anahtarları. .env'e yazılırsa boto3 istemcilerine doğrudan geçilir.
    # Boş bırakılırsa boto3 kendi varsayılan zincirini kullanır (aws configure,
    # ortam değişkenleri, IAM rolü vb.).
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    # --- AWS Rekognition ayarları ---
    rekognition_max_labels: int = 10
    rekognition_min_confidence: float = 70.0

    # --- AWS Kinesis Video Streams ---
    # WebRTC ile gelen kareler isteğe bağlı olarak bu KVS akışına da gönderilebilir.
    kvs_stream_name: str = "video-stream-app-demo"
    kvs_data_retention_hours: int = 24

    # --- Kare örnekleme ---
    # Maliyeti kontrol etmek için her N saniyede bir kare Rekognition'a gönderilir.
    sample_interval_seconds: float = 2.0

    # --- Geliştirme modu ---
    # True ise AWS çağrıları gerçekten yapılmaz, sahte (mock) veri üretilir.
    # AWS hesabı olmadan arayüzü/akışı test etmek için kullanışlıdır.
    mock_aws: bool = False

    # --- Sunucu ---
    host: str = "0.0.0.0"
    port: int = 8000


@lru_cache
def get_settings() -> Settings:
    """Ayarları bir kez yükleyip önbelleğe alır."""
    return Settings()


def boto3_client_kwargs() -> dict:
    """
    boto3.client(...) çağrılarına geçilecek ortak parametreler.

    .env'de erişim anahtarları tanımlıysa onları kullanır; tanımlı değilse
    yalnızca bölgeyi geçer ve boto3 kendi varsayılan kimlik zincirine düşer.
    """
    s = get_settings()
    kwargs: dict = {"region_name": s.aws_region}
    if s.aws_access_key_id and s.aws_secret_access_key:
        kwargs["aws_access_key_id"] = s.aws_access_key_id
        kwargs["aws_secret_access_key"] = s.aws_secret_access_key
    return kwargs
