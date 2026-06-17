"""
PostgreSQL bağlantısı ve SQLAlchemy oturum yönetimi.

Senkron SQLAlchemy 2.0 kullanılır. FastAPI'nin senkron uç noktaları otomatik
olarak iş parçacığı havuzunda çalıştırılır; asenkron WebRTC döngüsü içinde ise
veritabanı yazımları ``asyncio.to_thread`` ile sarılır (bkz. webrtc/signaling.py).
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,  # ölü bağlantıları otomatik yeniler
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Tüm ORM modelleri için temel sınıf."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI bağımlılığı: istek başına bir veritabanı oturumu sağlar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Tabloları oluşturur (yoksa). Uygulama açılışında çağrılır."""
    # modelleri kaydetmek için import edilmeli
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
