"""
Veritabanı modelleri (PostgreSQL tabloları).

İki tablo:
  - stream_sessions: her canlı video akışı oturumu (WebRTC bağlantısı).
  - detection_results: Rekognition'ın o oturum sırasında ürettiği etiketler.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StreamSession(Base):
    """Tek bir canlı video akışı oturumu."""

    __tablename__ = "stream_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # webrtc | kvs gibi akış kaynağı
    source: Mapped[str] = mapped_column(String(50), default="webrtc")
    # active | ended | error
    status: Mapped[str] = mapped_column(String(50), default="active")
    # bağlı KVS akışının adı (varsa)
    kvs_stream_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # işlenen toplam kare ve üretilen toplam etiket sayısı
    frames_processed: Mapped[int] = mapped_column(Integer, default=0)
    labels_detected: Mapped[int] = mapped_column(Integer, default=0)

    detections: Mapped[list["DetectionResult"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )


class DetectionResult(Base):
    """Rekognition'ın tek bir karede bulduğu tek bir nesne/etiket."""

    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("stream_sessions.id", ondelete="CASCADE"), index=True
    )

    label: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    # üst kategoriler, JSON metni olarak ("Animal, Pet" gibi)
    parents: Mapped[str | None] = mapped_column(Text, nullable=True)
    # bu etiketin ait olduğu karenin sıra numarası
    frame_index: Mapped[int] = mapped_column(Integer, default=0)

    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    session: Mapped["StreamSession"] = relationship(back_populates="detections")
