const form = document.getElementById("form");
const input = document.getElementById("url");
const errorEl = document.getElementById("error");
const saveBtn = document.getElementById("save");
const defaultBtn = document.getElementById("default");
const cancelBtn = document.getElementById("cancel");

let defaultUrl = "https://a113ntechnology.us.ci";

function available() {
  return typeof window.mygo === "object" && window.mygo !== null;
}

function errorText(err) {
  const message = err && err.message ? err.message : String(err);
  return message.replace(/^CallError:\s*/i, "");
}

function closeWindow() {
  if (available()) {
    window.mygo.window.close();
  } else {
    window.close();
  }
}

async function init() {
  if (!available()) {
    errorEl.textContent = "当前页面未在 MultipleUni 桌面客户端中运行。";
    saveBtn.disabled = true;
    return;
  }
  try {
    const info = await window.mygo.call("MultipleUni.State");
    defaultUrl = info.defaultUrl || defaultUrl;
    input.value = info.serverUrl || "";
  } catch (err) {
    errorEl.textContent = "读取当前服务器地址失败：" + errorText(err);
  }
  input.focus();
  input.select();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!available()) return;
  errorEl.textContent = "";
  const raw = input.value.trim();
  if (!raw) {
    errorEl.textContent = "请输入服务器地址。";
    input.focus();
    return;
  }
  saveBtn.disabled = true;
  saveBtn.textContent = "正在保存…";
  try {
    await window.mygo.call("MultipleUni.SetServer", raw);
    closeWindow();
  } catch (err) {
    errorEl.textContent = errorText(err);
    saveBtn.disabled = false;
    saveBtn.textContent = "保存并连接";
    input.focus();
  }
});

defaultBtn.addEventListener("click", () => {
  input.value = defaultUrl;
  errorEl.textContent = "";
  input.focus();
});

cancelBtn.addEventListener("click", closeWindow);

init();
