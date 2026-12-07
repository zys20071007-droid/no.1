const video = document.getElementById("video");
const canvas = document.getElementById("overlay");
const ctx = canvas.getContext("2d");

const btnStart = document.getElementById("btnStart");
const btnStop = document.getElementById("btnStop");
const btnArm = document.getElementById("btnArm");
const btnTrigger = document.getElementById("btnTrigger");
const btnReset = document.getElementById("btnReset");

const stateLabel = document.getElementById("stateLabel");
const gestureLabel = document.getElementById("gestureLabel");
const countLabel = document.getElementById("countLabel");
const logBanner = document.getElementById("logBanner");

let stream = null;
let rafId = null;
let state = "IDLE";
let gesture = "NONE";
let triggerCount = 0;

// 預設矩形 ROI（x, y, w, h）
const roi = { x: 240, y: 90, w: 480, h: 360 };

const STATE_COLOR = {
  IDLE: "#9ca3af",
  ACTIVE: "#22c55e",
  COOLDOWN: "#38bdf8",
};

function updateUI() {
  stateLabel.textContent = state;
  gestureLabel.textContent = gesture;
  countLabel.textContent = String(triggerCount);
}

function setBanner(text) {
  logBanner.textContent = text;
}

function drawFrame() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  if (video.readyState >= 2) {
    ctx.save();
    ctx.scale(-1, 1);
    ctx.drawImage(video, -canvas.width, 0, canvas.width, canvas.height);
    ctx.restore();
  }

  // 繪製 ROI 區域
  ctx.strokeStyle = STATE_COLOR[state] || "#22c55e";
  ctx.lineWidth = 3;
  ctx.strokeRect(roi.x, roi.y, roi.w, roi.h);

  ctx.fillStyle = STATE_COLOR[state] || "#22c55e";
  ctx.font = "18px sans-serif";
  ctx.fillText(`ROI (${state})`, roi.x + 10, roi.y - 10);

  rafId = requestAnimationFrame(drawFrame);
}

async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 1280, height: 720 },
      audio: false,
    });
    video.srcObject = stream;
    await video.play();
    btnStart.disabled = true;
    btnStop.disabled = false;
    setBanner("攝影機已啟動；請在 ROI 區域內測試狀態與手勢事件。");
  } catch (err) {
    setBanner(`無法開啟攝影機（仍可測試狀態與按鈕）：${err.message}`);
  }
  if (!rafId) {
    drawFrame();
  }
}

function stopCamera() {
  if (rafId) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
  if (stream) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
  video.srcObject = null;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  btnStart.disabled = false;
  btnStop.disabled = true;
  setBanner("攝影機已停止。");
}

btnStart.addEventListener("click", startCamera);
btnStop.addEventListener("click", stopCamera);

btnArm.addEventListener("click", () => {
  state = "ACTIVE";
  gesture = "OPEN_PALM";
  updateUI();
  setBanner("已進入 ACTIVE 操作狀態。");
});

btnTrigger.addEventListener("click", () => {
  if (state !== "ACTIVE") {
    setBanner("目前不在 ACTIVE 狀態，請先按「模擬啟動手勢 (ACTIVE)」。");
    return;
  }
  triggerCount += 1;
  gesture = "SWIPE_RIGHT";
  state = "COOLDOWN";
  updateUI();
  setBanner(`已觸發單次指令 #${triggerCount}（SWIPE_RIGHT），進入 COOLDOWN 冷卻中...`);

  setTimeout(() => {
    if (state === "COOLDOWN") {
      state = "ACTIVE";
      gesture = "NONE";
      updateUI();
      setBanner("冷卻結束，回到 ACTIVE 狀態。");
    }
  }, 700);
});

btnReset.addEventListener("click", () => {
  state = "IDLE";
  gesture = "NONE";
  updateUI();
  setBanner("已重設為 IDLE 待機狀態。");
});

updateUI();
drawFrame();