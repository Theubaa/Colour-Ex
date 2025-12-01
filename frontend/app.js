const API_BASE = "http://localhost:8000";

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("file-input");
const uploadBtn = document.getElementById("upload-btn");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");

let currentFiles = [];

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", isError);
}

function handleFiles(files) {
  currentFiles = Array.from(files);
  if (currentFiles.length === 0) {
    setStatus("No files selected.");
    return;
  }
  const names = currentFiles.map((f) => f.name).join(", ");
  setStatus(`Ready to extract colors from: ${names}`);
}

dropzone.addEventListener("click", () => {
  fileInput.click();
});

fileInput.addEventListener("change", (e) => {
  handleFiles(e.target.files);
});

dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
});

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
    handleFiles(e.dataTransfer.files);
  }
});

async function uploadAndExtract() {
  if (!currentFiles.length) {
    setStatus("Please select at least one file first.", true);
    return;
  }

  const formData = new FormData();
  currentFiles.forEach((file) => {
    formData.append("files", file);
  });

  uploadBtn.disabled = true;
  setStatus("Extracting colors…");

  try {
    const res = await fetch(`${API_BASE}/extract`, {
      method: "POST",
      body: formData,
    });

    if (!res.ok) {
      throw new Error(`Server returned ${res.status}`);
    }

    const data = await res.json();
    renderResults(data.files || []);
    setStatus("Extraction complete.");
  } catch (err) {
    console.error(err);
    setStatus("Failed to extract colors. Check that the backend is running.", true);
  } finally {
    uploadBtn.disabled = false;
  }
}

uploadBtn.addEventListener("click", () => {
  uploadAndExtract();
});

function renderResults(files) {
  resultsEl.innerHTML = "";
  if (!files.length) {
    return;
  }

  files.forEach((file) => {
    const card = document.createElement("div");
    card.className = "file-card";

    const header = document.createElement("div");
    header.className = "file-header";

    const nameEl = document.createElement("div");
    nameEl.className = "file-name";
    nameEl.textContent = file.file_name;

    const metaEl = document.createElement("div");
    metaEl.className = "file-meta";
    metaEl.textContent = `${(file.colors || []).length} colors`;

    header.appendChild(nameEl);
    header.appendChild(metaEl);
    card.appendChild(header);

    const palette = document.createElement("div");
    palette.className = "palette";

    (file.colors || []).forEach((color) => {
      const row = document.createElement("div");
      row.className = "color-row";

      const swatch = document.createElement("div");
      swatch.className = "color-swatch";
      swatch.style.backgroundColor = color.hex;

      const barWrapper = document.createElement("div");
      barWrapper.className = "color-bar-wrapper";

      const bar = document.createElement("div");
      bar.className = "color-bar";
      bar.style.backgroundColor = color.hex;
      bar.style.width = `${color.percentage}%`;
      barWrapper.appendChild(bar);

      const label = document.createElement("div");
      label.className = "color-label";
      const nameText = color.name ? `${color.name} ` : "";
      label.innerHTML = `${nameText}[<strong>${color.hex}</strong>] – ${color.percentage.toFixed(
        1
      )}% <span>${color.rgb.join(", ")}</span>`;

      const copyBtn = document.createElement("button");
      copyBtn.className = "hex-copy-btn";
      copyBtn.textContent = "Copy";
      copyBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(color.hex).catch(() => {});
      });

      row.appendChild(swatch);
      row.appendChild(barWrapper);
      label.appendChild(copyBtn);
      row.appendChild(label);

      palette.appendChild(row);
    });

    card.appendChild(palette);
    resultsEl.appendChild(card);
  });
}


