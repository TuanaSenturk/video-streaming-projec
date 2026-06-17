"""
WebRTC sinyalleşmesi ve canlı kare işleme.

Akış (mimari):

  1. Tarayıcı webcam'i ``getUserMedia`` ile yakalar, bir ``RTCPeerConnection``
     oluşturur, "detections" adında bir DataChannel açar ve SDP teklifini
     (offer) sunucuya yollar.
  2. Sunucu bu teklifi alır, kendi ``RTCPeerConnection``ını kurar, veritabanında
     bir ``StreamSession`` açar ve isteğe bağlı olarak bir AWS Kinesis Video
     akışını hazırlar.
  3. Gelen video track'inden sürekli kare okunur. Her ``SAMPLE_INTERVAL_SECONDS``
     saniyede bir kare JPEG'e çevrilip AWS Rekognition'a gönderilir.
  4. Bulunan etiketler hem PostgreSQL'e yazılır hem de DataChannel üzerinden
     anlık olarak tarayıcıya geri gönderilir (canlı katman).

Bu modül, "gerçek zamanlı video akışı yönetimi" + "video üzerinden analiz"
çıktısını WebRTC (seçilen video akışı teknolojisi) ile birleştirir.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import time

from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription

from app.aws.kinesis_video import get_kinesis_video_client
from app.aws.rekognition import get_rekognition_client
from app.config import get_settings
from app.database import SessionLocal
from app.models import DetectionResult, StreamSession

logger = logging.getLogger(__name__)
settings = get_settings()

# Açık olan tüm peer bağlantıları (kapatma sırasında temizlemek için)
_pcs: set[RTCPeerConnection] = set()


def _save_session_started(name: str, kvs_name: str | None) -> int:
    """Yeni oturum kaydı oluşturur ve id döndürür (senkron, thread içinde çağrılır)."""
    db = SessionLocal()
    try:
        session = StreamSession(
            name=name,
            source="webrtc",
            status="active",
            kvs_stream_name=kvs_name,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session.id
    finally:
        db.close()


def _save_detections(session_id: int, frame_index: int, labels: list[dict]) -> None:
    """Bir karedeki etiketleri DB'ye yazar ve sayaçları günceller (senkron)."""
    db = SessionLocal()
    try:
        for item in labels:
            db.add(
                DetectionResult(
                    session_id=session_id,
                    label=item["label"],
                    confidence=item["confidence"],
                    parents=", ".join(item.get("parents", [])) or None,
                    frame_index=frame_index,
                )
            )
        session = db.get(StreamSession, session_id)
        if session is not None:
            session.frames_processed += 1
            session.labels_detected += len(labels)
        db.commit()
    finally:
        db.close()


def _mark_session_ended(session_id: int) -> None:
    """Oturumu kapalı olarak işaretler (senkron)."""
    from datetime import datetime, timezone

    db = SessionLocal()
    try:
        session = db.get(StreamSession, session_id)
        if session is not None:
            session.status = "ended"
            session.ended_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


async def _process_track(track: MediaStreamTrack, session_id: int, channel_holder: dict) -> None:
    """
    Video track'inden kare okuyup belirli aralıklarla Rekognition'a gönderir.
    Sonuçları DB'ye yazar ve DataChannel üzerinden istemciye iletir.
    """
    rekognition = get_rekognition_client()
    last_sample = 0.0
    frame_index = 0

    logger.info("Oturum %s: kare işleme başladı.", session_id)
    try:
        while True:
            frame = await track.recv()  # av.VideoFrame
            now = time.monotonic()
            if now - last_sample < settings.sample_interval_seconds:
                continue
            last_sample = now
            frame_index += 1

            # Kareyi JPEG'e çevir (PIL üzerinden)
            image = frame.to_image()
            buf = io.BytesIO()
            image.save(buf, format="JPEG", quality=80)
            image_bytes = buf.getvalue()

            # Rekognition senkron olduğu için thread'e taşı (event loop'u bloklamaz)
            labels = await asyncio.to_thread(rekognition.detect_labels, image_bytes)

            # Veritabanına yaz
            await asyncio.to_thread(_save_detections, session_id, frame_index, labels)

            # İstemciye anlık gönder
            channel = channel_holder.get("channel")
            if channel is not None and channel.readyState == "open":
                payload = json.dumps(
                    {
                        "frame": frame_index,
                        "timestamp": time.time(),
                        "labels": labels,
                    }
                )
                channel.send(payload)

            logger.debug("Oturum %s kare %s: %s etiket", session_id, frame_index, len(labels))
    except Exception as exc:  # track kapanınca MediaStreamError fırlar
        logger.info("Oturum %s: kare işleme bitti (%s).", session_id, type(exc).__name__)


async def handle_offer(sdp: str, type_: str, session_name: str) -> dict:
    """
    Tarayıcıdan gelen WebRTC teklifini işler ve cevabı (answer) döndürür.

    Dönen sözlük: {"sdp": ..., "type": ..., "session_id": ...}
    """
    # 1) Kinesis Video akışını hazırla (AWS bulut entegrasyonu)
    kvs_name: str | None = None
    try:
        kvs = get_kinesis_video_client()
        info = await asyncio.to_thread(kvs.ensure_stream, settings.kvs_stream_name)
        kvs_name = info["stream_name"]
        logger.info("KVS akışı hazır: %s (%s)", kvs_name, info["status"])
    except Exception as exc:
        logger.warning("KVS akışı hazırlanamadı (devam ediliyor): %s", exc)

    # 2) Veritabanında oturum oluştur
    session_id = await asyncio.to_thread(_save_session_started, session_name, kvs_name)

    # 3) WebRTC bağlantısını kur
    pc = RTCPeerConnection()
    _pcs.add(pc)
    channel_holder: dict = {"channel": None}

    @pc.on("datachannel")
    def on_datachannel(channel):
        logger.info("Oturum %s: DataChannel açıldı (%s)", session_id, channel.label)
        channel_holder["channel"] = channel

    @pc.on("connectionstatechange")
    async def on_state_change():
        logger.info("Oturum %s: bağlantı durumu = %s", session_id, pc.connectionState)
        if pc.connectionState in ("failed", "closed", "disconnected"):
            await asyncio.to_thread(_mark_session_ended, session_id)
            await pc.close()
            _pcs.discard(pc)

    @pc.on("track")
    def on_track(track):
        logger.info("Oturum %s: track alındı (%s)", session_id, track.kind)
        if track.kind == "video":
            asyncio.ensure_future(_process_track(track, session_id, channel_holder))

        @track.on("ended")
        async def on_ended():
            await asyncio.to_thread(_mark_session_ended, session_id)

    # 4) Teklifi uygula, cevabı üret
    await pc.setRemoteDescription(RTCSessionDescription(sdp=sdp, type=type_))
    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return {
        "sdp": pc.localDescription.sdp,
        "type": pc.localDescription.type,
        "session_id": session_id,
    }


async def close_all_peers() -> None:
    """Uygulama kapanırken tüm peer bağlantılarını kapatır."""
    coros = [pc.close() for pc in _pcs]
    await asyncio.gather(*coros, return_exceptions=True)
    _pcs.clear()
