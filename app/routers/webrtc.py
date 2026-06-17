"""WebRTC sinyalleşme uç noktası."""

from fastapi import APIRouter

from app.schemas import WebRTCAnswer, WebRTCOffer
from app.webrtc.signaling import handle_offer

router = APIRouter(prefix="/api/webrtc", tags=["webrtc"])


@router.post("/offer", response_model=WebRTCAnswer)
async def webrtc_offer(offer: WebRTCOffer) -> WebRTCAnswer:
    """
    Tarayıcıdan gelen SDP teklifini alır, sunucu tarafında bir WebRTC bağlantısı
    kurar ve SDP cevabını döndürür. Aynı anda yeni bir akış oturumu başlatılır.
    """
    result = await handle_offer(offer.sdp, offer.type, offer.session_name)
    return WebRTCAnswer(**result)
