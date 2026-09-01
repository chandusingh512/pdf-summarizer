/**
 * PDF Summarizer AI — frontend application logic.
 * Handles file upload, API calls, progress display, and result rendering.
 */

// ── DOM references ──────────────────────────────────────────────────
const fileInput = document.getElementById("file-input");
const uploadZone = document.getElementById("upload-zone");
const fileInfo = document.getElementById("file-info");
const fileName = document.getElementById("file-name");
const fileSize = document.getElementById("file-size");
const removeFile = document.getElementById("remove-file");
const summaryTypeSelect = document.getElementById("summary-type");
const customPromptGroup = document.getElementById("custom-prompt-group");
const customPrompt = document.getElementById("custom-prompt");
const summarizeBtn = document.getElementById("summarize-btn");
const loading = document.getElementById("loading");
const summaryResult = document.getElementById("summary-result");
const summaryContent = document.getElementById("summary-content");
const summaryMeta = document.getElementById("summary-meta");
const copyBtn = document.getElementById("copy-btn");
const downloadBtn = document.getElementById("download-btn");
const newBtn = document.getElementById("new-btn");
const usageBadge = document.getElementById("usage-badge");
const toastContainer = document.getElementById("toast-container");

// Progress elements
const progressCircle = document.getElementById("progress-circle");
const progressPercent = document.getElementById("progress-percent");
const loadingText = document.getElementById("loading-text");
const progressSteps = document.getElementById("progress-steps");

let selectedFile = null;
let lastSummary = "";

// ── Progress stages (mapped to real processing steps) ───────────────
const STAGES = [
    { label: "Uploading PDF",            percent: 10 },
    { label: "Extracting text from PDF",  percent: 30 },
    { label: "Sending to AI for analysis", percent: 50 },
    { label: "AI is reading your document", percent: 70 },
    { label: "Generating summary",        percent: 85 },
    { label: "Finalizing results",        percent: 95 },
];

// circumference of the SVG circle: 2 * π * r (r=52)
const CIRCUMFERENCE = 2 * Math.PI * 52;

let progressTimer = null;

function setProgress(percent, stageLabel) {
    const offset = CIRCUMFERENCE - (percent / 100) * CIRCUMFERENCE;
    progressCircle.style.strokeDashoffset = offset;
    progressPercent.textContent = `${Math.round(percent)}%`;
    if (stageLabel) loadingText.textContent = stageLabel;
}

function renderStepList() {
    progressSteps.innerHTML = "";
    STAGES.forEach((stage) => {
        const div = document.createElement("div");
        div.className = "progress-step";
        div.dataset.label = stage.label;

        const icon = document.createElement("span");
        icon.className = "progress-step-icon";
        icon.textContent = "○";

        const text = document.createElement("span");
        text.textContent = stage.label;

        div.appendChild(icon);
        div.appendChild(text);
        progressSteps.appendChild(div);
    });
}

function updateStepList(currentIndex) {
    const steps = progressSteps.querySelectorAll(".progress-step");
    steps.forEach((step, i) => {
        const icon = step.querySelector(".progress-step-icon");
        step.classList.remove("done", "active");
        if (i < currentIndex) {
            step.classList.add("done");
            icon.textContent = "✓";
        } else if (i === currentIndex) {
            step.classList.add("active");
            icon.textContent = "●";
        } else {
            icon.textContent = "○";
        }
    });
}

/**
 * Animate progress through stages at timed intervals.
 * The AI call is a single request so we simulate stage transitions
 * based on typical processing time (~10-30 seconds).
 */
function startProgress() {
    renderStepList();
    setProgress(0, STAGES[0].label);
    updateStepList(0);

    let currentStage = 0;

    // Stage timings in ms — front-loaded so early stages feel fast
    const timings = [800, 1200, 2000, 4000, 6000, 8000];

    function advanceStage() {
        currentStage++;
        if (currentStage >= STAGES.length) {
            clearInterval(progressTimer);
            return;
        }
        setProgress(STAGES[currentStage].percent, STAGES[currentStage].label);
        updateStepList(currentStage);
    }

    // Schedule each stage transition
    let elapsed = 0;
    const timeouts = [];
    for (let i = 0; i < timings.length; i++) {
        elapsed += timings[i];
        timeouts.push(setTimeout(advanceStage, elapsed));
    }
    // Store timeouts so we can clear them on completion
    progressTimer = timeouts;
}

function completeProgress() {
    // Clear any pending stage timeouts
    if (Array.isArray(progressTimer)) {
        progressTimer.forEach(clearTimeout);
    }
    setProgress(100, "Complete!");
    updateStepList(STAGES.length);
}

function resetProgress() {
    if (Array.isArray(progressTimer)) {
        progressTimer.forEach(clearTimeout);
    }
    progressTimer = null;
    setProgress(0, "");
    progressSteps.innerHTML = "";
    progressCircle.style.strokeDashoffset = CIRCUMFERENCE;
}

// ── Helpers ─────────────────────────────────────────────────────────

function formatBytes(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KB";
    return (bytes / 1048576).toFixed(1) + " MB";
}

function showToast(message, type = "success") {
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    toastContainer.appendChild(toast);
    setTimeout(() => toast.remove(), 5000);
}

/**
 * Convert basic markdown (bold, bullets, numbered lists) to HTML.
 * Summaries come from our own AI backend so basic formatting is safe.
 */
function markdownToHtml(text) {
    let html = text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/^[-*]\s+(.+)$/gm, "<li>$1</li>")
        .replace(/^\d+\.\s+(.+)$/gm, "<li>$1</li>")
        .replace(/\n\n/g, "</p><p>")
        .replace(/\n/g, "<br>");

    html = html.replace(/((?:<li>.*?<\/li>\s*(?:<br>)?)+)/g, "<ul>$1</ul>");
    html = html.replace(/<ul>(.*?)<\/ul>/gs, (match) =>
        match.replace(/<br>/g, "")
    );

    return `<p>${html}</p>`;
}

// ── Usage tracking ──────────────────────────────────────────────────

async function loadUsage() {
    try {
        const res = await fetch("/api/usage");
        if (!res.ok) return;
        const json = await res.json();
        const { used, limit, remaining } = json.data;
        usageBadge.textContent = `${remaining}/${limit} free today`;
        usageBadge.className = "usage-badge";
        if (remaining === 1) usageBadge.classList.add("warning");
        if (remaining === 0) usageBadge.classList.add("exhausted");
    } catch {
        usageBadge.textContent = "Usage unavailable";
    }
}

// ── File selection ──────────────────────────────────────────────────

function setFile(file) {
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
        showToast("Please select a valid PDF file.", "error");
        return;
    }
    if (file.size > 50 * 1024 * 1024) {
        showToast("File too large. Maximum is 50 MB.", "error");
        return;
    }
    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatBytes(file.size);
    fileInfo.style.display = "flex";
    uploadZone.style.display = "none";
    summarizeBtn.disabled = false;
}

function clearFile() {
    selectedFile = null;
    fileInput.value = "";
    fileInfo.style.display = "none";
    uploadZone.style.display = "";
    summarizeBtn.disabled = true;
}

// ── Event listeners: file upload ────────────────────────────────────

fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) setFile(fileInput.files[0]);
});

uploadZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadZone.classList.add("drag-over");
});

uploadZone.addEventListener("dragleave", () => {
    uploadZone.classList.remove("drag-over");
});

uploadZone.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadZone.classList.remove("drag-over");
    if (e.dataTransfer.files.length > 0) setFile(e.dataTransfer.files[0]);
});

removeFile.addEventListener("click", clearFile);

// ── Event listener: summary type toggle ─────────────────────────────

summaryTypeSelect.addEventListener("change", () => {
    customPromptGroup.style.display =
        summaryTypeSelect.value === "custom" ? "block" : "none";
});

// ── Event listener: summarize button ────────────────────────────────

summarizeBtn.addEventListener("click", async () => {
    if (!selectedFile) return;

    summarizeBtn.disabled = true;
    summaryResult.classList.remove("visible");
    loading.classList.add("visible");
    startProgress();

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("summary_type", summaryTypeSelect.value);
    if (summaryTypeSelect.value === "custom") {
        formData.append("custom_prompt", customPrompt.value);
    }

    try {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 120_000);

        const res = await fetch("/api/summarize", {
            method: "POST",
            body: formData,
            signal: controller.signal,
        });
        clearTimeout(timeout);

        const json = await res.json();

        if (!json.success) {
            resetProgress();
            showToast(json.message || "Something went wrong.", "error");
            return;
        }

        // Show 100% before displaying results
        completeProgress();
        await new Promise((r) => setTimeout(r, 600));

        lastSummary = json.data.summary;
        summaryContent.innerHTML = markdownToHtml(lastSummary);

        const info = json.data.pdf_info;
        summaryMeta.innerHTML = "";
        const metaItems = [
            info.filename,
            `${info.total_pages} pages`,
            `${json.data.summary_type} summary`,
            `${json.data.tokens_used.toLocaleString()} tokens`,
        ];
        metaItems.forEach((text) => {
            const span = document.createElement("span");
            span.textContent = text;
            summaryMeta.appendChild(span);
        });

        summaryResult.classList.add("visible");
        summaryResult.scrollIntoView({ behavior: "smooth", block: "start" });
        loadUsage();
        showToast("PDF summarized successfully!");
    } catch (err) {
        resetProgress();
        if (err.name === "AbortError") {
            showToast("Request timed out. Try a smaller PDF.", "error");
        } else {
            showToast("Network error. Please check your connection.", "error");
        }
    } finally {
        loading.classList.remove("visible");
        summarizeBtn.disabled = false;
        resetProgress();
    }
});

// ── Event listeners: result actions ─────────────────────────────────

copyBtn.addEventListener("click", async () => {
    try {
        await navigator.clipboard.writeText(lastSummary);
        showToast("Copied to clipboard!");
    } catch {
        showToast("Could not copy. Try selecting the text manually.", "error");
    }
});

downloadBtn.addEventListener("click", () => {
    const blob = new Blob([lastSummary], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "summary.txt";
    a.click();
    URL.revokeObjectURL(url);
});

newBtn.addEventListener("click", () => {
    clearFile();
    summaryResult.classList.remove("visible");
    customPrompt.value = "";
    summaryTypeSelect.value = "detailed";
    customPromptGroup.style.display = "none";
    window.scrollTo({ top: 0, behavior: "smooth" });
});

// ── Initialise ──────────────────────────────────────────────────────
loadUsage();
