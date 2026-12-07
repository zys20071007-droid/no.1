const video = document.getElementById("video");
const canvas = document.getElementById("overlay");
const ctx = canvas.getContext("2d");

const btnStart = document.getElementById("btnStart");
const btnStop = document.getElementById("btnStop");
const btnReset = document.getElementById("btnReset");
const stateLabel = document.getElementById("stateLabel");
const gestureLabel = document.getElementById("gestureLabel");
const countLabel = document.getElementById("countLabel");
const fpsLabel = document.getElementById("fpsLabel");
const logBanner = document.getElementById("logBanner");

let stream = null;
let rafId = null;
let isProcessing = false;

// 狀態機參數
let state = "IDLE"; // IDLE | ARMING | ACTIVE | COOLDOWN
let triggerCount = 0;
let armStartTime = 0;
let cooldownEndTime = 0;
let lastActiveTime = 0;
let palmHistory = []; // 儲存最近幾幀的 { x, t } 判斷揮動

const ARM_HOLD_MS = 600;       // 張開手掌維持 0.6 秒啟動
const COOLDOWN_MS = 800;       // 單次指令觸發後冷卻 0.8 秒
const IDLE_TIMEOUT_MS = 6000;  // 6 秒無操作自動退回 IDLE

// ROI 有效操作區域（對應 960x540 Canvas）
const roi = { x: 240, y: 70, w: 480, h: 400 };
const STATE_COLOR = {
  IDLE: "#9ca3af",
  ARMING: "#facc15",
  ACTIVE: "#22c55e",
  COOLDOWN: "#38bdf8",
};

// 初始化 MediaPipe Hands
const hands = new Hands({
  locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`,
});
hands.setOptions({
  maxNumHands: 1,
  modelComplexity: 1,
  minDetectionConfidence: 0.55,
  minTrackingConfidence: 0.5,
});

// 判斷靜態手勢（五指伸直 / 握拳 / 剪刀手）
function classifyStaticGesture(lms) {
  const indexUp = lms[8].y < lms[6].y;
  const middleUp = lms[12].y < lms[10].y;
  const ringUp = lms[16].y < lms[14].y;
  const pinkyUp = lms[20].y < lms[18].y;
  const upCount = [indexUp, middleUp, ringUp, pinkyUp].filter(Boolean).length;

  if (upCount >= 4) return "OPEN_PALM";
  if (upCount === 0) return "FIST";
  if (indexUp && middleUp && !ringUp && !pinkyUp) return "PEACE";
  return "OTHER";
}

// 判斷動態左右揮動
function detectSwipe(palmX, now) {
  palmHistory.push({ x: palmX, t: now });
  palmHistory = palmHistory.filter((item) => now - item.t <= 350);
  if (palmHistory.length < 4) return null;

  const dx = palmX - palmHistory[0].x;
  if (dx > 130) {
    palmHistory = [];
    return "SWIPE_RIGHT";
  }
  if (dx < -130) {
    palmHistory = [];
    return "SWIPE_LEFT";
  }
  return null;
}

let prevFrameTime = performance.now();
let smoothFps = 0;

hands.onResults((results) => {
  const now = performance.now();
  const dt = now - prevFrameTime;
  if (dt > 0) {
    const instFps = 1000 / dt;
    smoothFps = smoothFps ? smoothFps * 0.85 + instFps * 0.15 : instFps;
    fpsLabel.textContent = smoothFps.toFixed(1);
  }
  prevFrameTime = now;

  // 1. 鏡像繪製影像
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.scale(-1, 1);
  ctx.drawImage(results.image, -canvas.width, 0, canvas.width, canvas.height);
  ctx.restore();

  let handInRoi = false;
  let staticGesture = "NONE";
  let dynamicEvent = null;

  // 2. 處理手部關鍵點與鏡像 X 座標校正
  if (results.multiHandLandmarks && results.multiHandLandmarks.length > 0) {
    const rawLms = results.multiHandLandmarks[0];
    const lms = rawLms.map((lm) => ({ ...lm, x: 1 - lm.x }));

    drawConnectors(ctx, lms, HAND_CONNECTIONS, { color: "#00ffcc", lineWidth: 2 });
    drawLandmarks(ctx, lms, { color: "#ff3366", lineWidth: 1, radius: 3 });

    // 掌心中心點（手腕 0 與中指根部 9 中點）
    const palmX = ((lms[0].x + lms[9].x) * 0.5) * canvas.width;
    const palmY = ((lms[0].y + lms[9].y) * 0.5) * canvas.height;

    handInRoi =
      palmX >= roi.x &&
      palmX <= roi.x + roi.w &&
      palmY >= roi.y &&
      palmY <= roi.y + roi.h;

    ctx.beginPath();
    ctx.arc(palmX, palmY, 7, 0, 2 * Math.PI);
    ctx.fillStyle = handInRoi ? "#22c55e" : "#ef4444";
    ctx.fill();

    if (handInRoi) {
      staticGesture = classifyStaticGesture(lms);
      if (state === "ACTIVE") {
        dynamicEvent = detectSwipe(palmX, now);
      }
    }
  }

  // 3. 意圖狀態機更新
  if (!handInRoi) {
    state = "IDLE";
    palmHistory = [];
  } else if (state === "IDLE") {
    if (staticGesture === "OPEN_PALM") {
      state = "ARMING";
      armStartTime = now;
      logBanner.textContent = "偵測到啟動手勢，請保持張開手掌...";
    }
  } else if (state === "ARMING") {
    if (staticGesture !== "OPEN_PALM") {
      state = "IDLE";
    } else if (now - armStartTime >= ARM_HOLD_MS) {
      state = "ACTIVE";
      lastActiveTime = now;
      palmHistory = [];
      logBanner.textContent = "已進入操作模式 (ACTIVE)！可左右揮動、比耶(PEACE)或握拳退出。";
    }
  } else if (state === "ACTIVE") {
    if (staticGesture === "FIST") {
      state = "IDLE";
      logBanner.textContent = "偵測到握拳停止手勢，已退回待機 (IDLE)。";
    } else if (now - lastActiveTime > IDLE_TIMEOUT_MS) {
      state = "IDLE";
      logBanner.textContent = "操作逾時，已自動退回待機 (IDLE)。";
    } else if (dynamicEvent === "SWIPE_RIGHT" || dynamicEvent === "SWIPE_LEFT" || staticGesture === "PEACE") {
      const cmd = dynamicEvent || staticGesture;
      triggerCount += 1;
      countLabel.textContent = String(triggerCount);
      state = "COOLDOWN";
      cooldownEndTime = now + COOLDOWN_MS;
      logBanner.textContent = `成功觸發指令：【${cmd}】（累計 ${triggerCount} 次）`;
    }
  } else if (state === "COOLDOWN") {
    if (now >= cooldownEndTime) {
      state = "ACTIVE";
      lastActiveTime = now;
      palmHistory = [];
    }
  }

  // 4. 更新介面與繪製 ROI 框線
  stateLabel.textContent = state;
  gestureLabel.textContent = dynamicEvent || staticGesture;

  ctx.strokeStyle = STATE_COLOR[state] || "#9ca3af";
  ctx.lineWidth = state === "ACTIVE" ? 4 : 2.5;
  ctx.strokeRect(roi.x, roi.y, roi.w, roi.h);

  if (state === "ARMING") {
    const ratio = Math.min(1, (now - armStartTime) / ARM_HOLD_MS);
    ctx.fillStyle = "#facc15";
    ctx.fillRect(roi.x, roi.y - 12, roi.w * ratio, 6);
  }
});

async function processLoop() {
  if (!stream) return;
  if (video.readyState >= 2 && !isProcessing) {
    isProcessing = true;
    try {
      await hands.send({ image: video });
    } finally {
      isProcessing = false;
    }
  }
  rafId = requestAnimationFrame(processLoop);
}

async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 960, height: 540, facingMode: "user" },
      audio: false,
    });
    video.srcObject = stream;
    await video.play();
    btnStart.disabled = true;
    btnStop.disabled = false;
    logBanner.textContent = "模型載入完成，請將張開手掌伸入中央方框內。";
    processLoop();
  } catch (err) {
    logBanner.textContent = `無法開啟攝影機：${err.message}`;
  }
}

function stopCamera() {
  if (rafId) cancelAnimationFrame(rafId);
  if (stream) stream.getTracks().forEach((t) => t.stop());
  stream = null;
  state = "IDLE";
  stateLabel.textContent = "IDLE";
  gestureLabel.textContent = "NONE";
  btnStart.disabled = false;
  btnStop.disabled = true;
  logBanner.textContent = "鏡頭已停止。";
}

btnStart.addEventListener("click", startCamera);
btnStop.addEventListener("click", stopCamera);
btnReset.addEventListener("click", () => {
  state = "IDLE";
  triggerCount = 0;
  palmHistory = [];
  stateLabel.textContent = "IDLE";
  gestureLabel.textContent = "NONE";
  countLabel.textContent = "0";
  logBanner.textContent = "狀態與計數已重設。";
});