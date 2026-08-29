document.getElementById("save").onclick = async () => {
  const url = document.getElementById("url").value.trim() || "http://127.0.0.1:8787";
  await chrome.storage.sync.set({ backendUrl: url });
  document.getElementById("save").textContent = "Saved";
};

chrome.storage.sync.get("backendUrl", (data) => {
  document.getElementById("url").value = data.backendUrl || "http://127.0.0.1:8787";
});
