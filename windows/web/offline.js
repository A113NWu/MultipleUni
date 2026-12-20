const serverEl = document.getElementById("server-url");
const statusText = document.getElementById("status-text");
const spinner = document.getElementById("spinner");
const retryBtn = document.getElementById("retry");
const settingsBtn = document.getElementById("settings");

const RETRY_INTERVAL = 5;
let countdown = RETRY_INTERVAL;
let busy = false;
let connected = false;
let failure = "";

function available() {
  return typeof window.mygo === "object" && window.mygo !== null;
}

function setStatus(text, spinning) {
  statusText.textContent = text;
  spinner.classList.toggle("hidden", !spinning);
}

function countdownText() {
  const base = failure ? failure + " " : "";
  return base + `${countdown} 秒后自动重试…`;
}

async function loadState() {
  if (!available()) {
    setStatus("当前页面未在 MultipleUni 桌面客户端中运行。", false);
    return;
  }
  try {
    const info = await window.mygo.call("MultipleUni.State");
    serverEl.textContent = info.serverUrl || "未知";
  } catch (err) {
    serverEl.textContent = "未知";
  }
}

async function retry() {
  if (busy || connected) return;
  if (!available()) {
    setStatus("当前页面未在 MultipleUni 桌面客户端中运行。", false);
    return;
  }
  busy = true;
  failure = "";
  setStatus("正在重试连接…", true);
  try {
    const ok = await window.mygo.call("MultipleUni.Retry");
    if (ok) {
      connected = true;
      setStatus("连接成功，正在打开页面…", true);
      return;
    }
    failure = "仍然无法连接，请检查网络或服务器地址。";
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    failure = "重试失败：" + message;
  }
  busy = false;
  countdown = RETRY_INTERVAL;
  setStatus(countdownText(), false);
}

retryBtn.addEventListener("click", () => {
  countdown = RETRY_INTERVAL;
  failure = "";
  retry();
});

settingsBtn.addEventListener("click", async () => {
  if (!available()) return;
  try {
    await window.mygo.call("MultipleUni.OpenSettings");
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    setStatus("无法打开设置窗口：" + message, false);
  }
});

setInterval(() => {
  if (busy || connected) return;
  countdown -= 1;
  if (countdown <= 0) {
    retry();
    return;
  }
  setStatus(countdownText(), false);
}, 1000);

loadState().then(() => {
  setStatus(countdownText(), false);
});
