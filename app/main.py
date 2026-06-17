"""
Video Akışı ve İşleme Uygulaması - FastAPI giriş noktası.

Teknolojiler:
  - Backend: Python + FastAPI
  - Video akışı: WebRTC (aiortc)
  - Video işleme: AWS Rekognition
  - Veritabanı: PostgreSQL (SQLAlchemy)
  - Bulut: AWS (Kinesis Video Streams + Rekognition)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import init_db
from app.routers import detections, streams, webrtc
from app.webrtc.signaling import close_all_peers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("app")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Açılış: tabloları oluştur
    logger.info("Uygulama başlatılıyor. AWS bölgesi=%s, MOCK=%s", settings.aws_region, settings.mock_aws)
    init_db()
    logger.info("Veritabanı tabloları hazır.")
    yield
    # Kapanış: WebRTC bağlantılarını temizle
    await close_all_peers()
    logger.info("Tüm WebRTC bağlantıları kapatıldı.")


app = FastAPI(
    title="Video Akışı ve İşleme Uygulaması",
    description="WebRTC + AWS Rekognition + Kinesis Video Streams + PostgreSQL",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# API yönlendiricileri
app.include_router(webrtc.router)
app.include_router(streams.router)
app.include_router(detections.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    """Servis sağlık kontrolü."""
    return {
        "status": "ok",
        "aws_region": settings.aws_region,
        "mock_aws": settings.mock_aws,
        "kvs_stream": settings.kvs_stream_name,
    }


# Frontend (statik dosyalar) — en sona, diğer rotaları gölgelememesi için
app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Ana arayüzü döndürür."""
    return FileResponse("frontend/index.html")
