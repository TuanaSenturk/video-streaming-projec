// ============================================================================
// Sinyal Odası — istemci mantığı
// getUserMedia ile webcam yakalar, WebRTC ile sunucuya akıtır, DataChannel'dan
// gelen Rekognition etiketlerini canlı gösterir.
// ============================================================================

const els = {
  video: document.getElementById("video"),
  overlay: document.getElementById("overlay"),
  stage: document.querySelector(".stage"),
  tally: document.getElementById("tally"),
  tallyLabel: document.getElementById("tallyLabel"),
  sessionName: document.getElementById("sessionName"),
  startBtn: document.getElementById("startBtn"),
  stopBtn: document.getElementById("stopBtn"),
  feed: document.getElementById("feed"),
  feedEmpty: document.getElementById("feedEmpty"),
  frameCounter: document.getElementById("frameCounter"),
  statFrames: document.getElementById("statFrames"),
  statLabels: document.getElementById("statLabels"),
  statSession: document.getElementById("statSession"),
  bars: document.getElementById("bars"),
  health: document.getElementById("health"),
  healthText: document.getElementById("healthText"),
};

let pc = null;
let localStream = null;
let sessionId = null;
let totalFrames = 0;
let totalLabels = 0;
let summaryTimer = null;

// ---- Sağlık kontrolü ----
async function checkHealth() {
  try {
    const r = await fetch("/api/health");
    const data = await r.json();
    els.health.classList.add("ok");
    els.health.classList.remove("down");
    els.healthText.textContent = data.mock_aws
      ? `MOCK · bölge ${data.aws_region}`
      : `AWS bağlı · ${data.aws_region}`;
  } catch {
    els.health.classList.add("down");
    els.health.classList.remove("ok");
    els.healthText.textContent = "Servise ulaşılamıyor";
  }
}

// ---- Yayını başlat ----
async function start() {
  els.startBtn.disabled = true;
  try {
    localStream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720 },
      audio: false,
    });
  } catch (err) {
    alert("Kameraya erişilemedi: " + err.message);
    els.startBtn.disabled = false;
    return;
  }

  els.video.srcObject = localStream;
  els.stage.classList.add("live");

  pc = new RTCPeerConnection({
    iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
  });

  // Tespit kanalı (sunucu bunun üzerinden etiket gönderir)
  const channel = pc.createDataChannel("detections");
  channel.onmessage = (e) => onDetections(JSON.parse(e.data));

  // Video track'i ekle
  localStream.getTracks().forEach((t) => pc.addTrack(t, localStream));

  pc.onconnectionstatechange = () => {
    if (pc.connectionState === "connected") setLive(true);
    if (["failed", "disconnected", "closed"].includes(pc.connectionState)) setLive(false);
  };

  // Teklif oluştur ve gönder
  const offer = await pc.createOffer();
  await pc.setLocalDescription(offer);

  const resp = await fetch("/api/webrtc/offer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sdp: pc.localDescription.sdp,
      type: pc.localDescription.type,
      session_name: els.sessionName.value || "İsimsiz Oturum",
    }),
  });

  const answer = await resp.json();
  sessionId = answer.session_id;
  els.statSession.textContent = `oturum #${sessionId}`;
  await pc.setRemoteDescription({ sdp: answer.sdp, type: answer.type });

  els.stopBtn.disabled = false;
  els.feedEmpty.style.display = "none";

  // Özeti periyodik tazele
  summaryTimer = setInterval(refreshSummary, 4000);
}

// ---- Yayını durdur ----
function stop() {
  setLive(false);
  if (summaryTimer) clearInterval(summaryTimer);
  if (pc) { pc.close(); pc = null; }
  if (localStream) { localStream.getTracks().forEach((t) => t.stop()); localStream = null; }
  els.video.srcObject = null;
  els.stage.classList.remove("live");
  els.startBtn.disabled = false;
  els.stopBtn.disabled = true;
  if (sessionId) refreshSummary();
}

function setLive(isLive) {
  els.tally.dataset.live = String(isLive);
  els.tallyLabel.textContent = isLive ? "YAYINDA" : "YAYIN KAPALI";
}

// ---- Gelen tespitleri göster ----
function onDetections(data) {
  totalFrames += 1;
  totalLabels += data.labels.length;
  els.frameCounter.textContent = `kare ${data.frame}`;
  els.statFrames.textContent = totalFrames;
  els.statLabels.textContent = totalLabels;

  const ts = new Date(data.timestamp * 1000).toLocaleTimeString("tr-TR");
  const item = document.createElement("li");
  item.className = "feed-item";

  const tags = data.labels
    .map((l) => `<span class="tag">${escapeHtml(l.label)} <b>%${l.confidence.toFixed(0)}</b></span>`)
    .join("");

  item.innerHTML = `
    <div class="fi-top"><span>kare #${data.frame}</span><span>${ts}</span></div>
    <div class="fi-tags">${tags || '<span class="tag">nesne yok</span>'}</div>
  `;
  els.feed.prepend(item);

  // Akışı kısa tut (son 30 kayıt)
  while (els.feed.children.length > 31) els.feed.removeChild(els.feed.lastChild);
}

// ---- Özet barları ----
async function refreshSummary() {
  if (!sessionId) return;
  try {
    const r = await fetch(`/api/detections/session/${sessionId}/summary`);
    const rows = await r.json();
    if (!rows.length) return;

    const max = Math.max(...rows.map((x) => x.count));
    els.bars.innerHTML = rows
      .slice(0, 8)
      .map(
        (row) => `
        <div class="bar-row">
          <span class="bar-label">${escapeHtml(row.label)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${(row.count / max) * 100}%"></div></div>
          <span class="bar-meta">${row.count}× · <b>%${row.avg_confidence.toFixed(0)}</b></span>
        </div>`
      )
      .join("");
  } catch {
    /* sessiz geç */
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])
  );
}

els.startBtn.addEventListener("click", start);
els.stopBtn.addEventListener("click", stop);
checkHealth();
