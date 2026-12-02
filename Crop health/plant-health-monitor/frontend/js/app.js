/**
 * frontend/js/app.js
 * ------------------
 * Main application coordinator for Plant Health Scanner & Dashboard.
 */

document.addEventListener("DOMContentLoaded", () => {
  // DOM Elements
  const videoElem = document.getElementById("camera-stream");
  const canvasElem = document.getElementById("capture-canvas");
  const previewElem = document.getElementById("image-preview");
  const guideElem = document.getElementById("viewfinder-guide");
  const spinnerElem = document.getElementById("analysis-spinner");
  const spinnerText = document.getElementById("spinner-status-text");
  const alertBanner = document.getElementById("alert-banner");

  const btnStartCamera = document.getElementById("btn-start-camera");
  const btnCapture = document.getElementById("btn-capture");
  const btnRetake = document.getElementById("btn-retake");
  const btnTriggerUpload = document.getElementById("btn-trigger-upload");
  const fileInput = document.getElementById("file-input");
  const btnAnalyze = document.getElementById("btn-analyze");
  const cropSelector = document.getElementById("crop-selector");

  // Results Elements
  const resultsPanel = document.getElementById("results-panel");
  const resHealthBadge = document.getElementById("res-health-badge");
  const resDiseaseName = document.getElementById("res-disease-name");
  const resCropTag = document.getElementById("res-crop-tag");
  const resConfCircle = document.getElementById("res-confidence-badge");
  const resConfVal = document.getElementById("res-confidence-val");
  const resConfProgress = document.getElementById("confidence-progress");
  const resConfBarText = document.getElementById("confidence-bar-text");
  const resExplBox = document.getElementById("res-explanation-box");
  const resExplText = document.getElementById("res-explanation-text");
  const resCandidatesList = document.getElementById("res-candidates-list");
  const resSymptomsList = document.getElementById("res-symptoms-list");
  const resCausesText = document.getElementById("res-causes-text");
  const resPreventiveList = document.getElementById("res-preventive-list");
  const resManagementList = document.getElementById("res-management-list");
  const resNextstepsList = document.getElementById("res-nextsteps-list");
  const resModelVersion = document.getElementById("res-model-version");

  // Modal Elements
  const modalBackdrop = document.getElementById("detail-modal");
  const modalTitle = document.getElementById("modal-title");
  const modalBody = document.getElementById("modal-body");
  const btnCloseModal = document.getElementById("btn-close-modal");

  // App State
  let currentImageBlob = null;
  const camera = new CameraController(videoElem, canvasElem, previewElem, guideElem);

  // Initialize System Status Check
  checkSystemStatus();

  // Navigation Tabs
  document.querySelectorAll(".nav-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".nav-tab").forEach(t => t.classList.remove("active"));
      document.querySelectorAll(".tab-content").forEach(tc => tc.classList.remove("active"));

      tab.classList.add("active");
      const targetId = tab.getAttribute("data-tab");
      const targetContent = document.getElementById(targetId);
      if (targetContent) targetContent.classList.add("active");

      // Auto-refresh data on tab switches
      if (targetId === "tab-dashboard") loadDashboardData();
      if (targetId === "tab-history") loadHistoryData();
    });
  });

  // Camera Actions
  btnStartCamera.addEventListener("click", async () => {
    try {
      hideAlert();
      await camera.start();
      btnStartCamera.classList.add("hidden");
      btnCapture.classList.remove("hidden");
      btnRetake.classList.add("hidden");
      btnAnalyze.disabled = true;
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  btnCapture.addEventListener("click", async () => {
    try {
      currentImageBlob = await camera.capture();
      btnCapture.classList.add("hidden");
      btnRetake.classList.remove("hidden");
      btnAnalyze.disabled = false;
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  btnRetake.addEventListener("click", async () => {
    try {
      hideAlert();
      resultsPanel.classList.add("hidden");
      await camera.retake();
      btnRetake.classList.add("hidden");
      btnCapture.classList.remove("hidden");
      btnAnalyze.disabled = true;
      currentImageBlob = null;
    } catch (err) {
      showAlert(err.message, "error");
    }
  });

  // Upload Actions
  btnTriggerUpload.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (!file.type.startsWith("image/")) {
      showAlert("Please select a valid image file (JPEG, PNG, WEBP).", "error");
      return;
    }

    currentImageBlob = file;
    camera.showImagePreview(file);

    btnStartCamera.classList.remove("hidden");
    btnCapture.classList.add("hidden");
    btnRetake.classList.add("hidden");
    btnAnalyze.disabled = false;
    resultsPanel.classList.add("hidden");
    hideAlert();
  });

  // Analyze Action
  btnAnalyze.addEventListener("click", async () => {
    if (!currentImageBlob) {
      showAlert("Please capture or upload an image first.", "error");
      return;
    }

    hideAlert();
    setLoading(true, "Scanning foliar features with MobileNetV2...");

    const cropHint = cropSelector.value || null;

    try {
      // Step update for smooth UX
      setTimeout(() => { if (spinnerElem && !spinnerElem.classList.contains("hidden")) spinnerText.textContent = "Classifying against agricultural disease taxonomy..."; }, 500);

      const result = await PlantHealthAPI.analyzePlant(currentImageBlob, cropHint);
      renderResults(result);
    } catch (err) {
      showAlert(err.message || "Failed to analyze plant health.", "error");
    } finally {
      setLoading(false);
    }
  });

  // Modal Close
  btnCloseModal.addEventListener("click", () => modalBackdrop.classList.add("hidden"));
  modalBackdrop.addEventListener("click", (e) => {
    if (e.target === modalBackdrop) modalBackdrop.classList.add("hidden");
  });

  // History Filter
  const historyFilter = document.getElementById("history-filter-status");
  if (historyFilter) {
    historyFilter.addEventListener("change", () => loadHistoryData(historyFilter.value));
  }
  const btnRefreshHistory = document.getElementById("btn-refresh-history");
  if (btnRefreshHistory) {
    btnRefreshHistory.addEventListener("click", () => loadHistoryData(historyFilter ? historyFilter.value : ""));
  }

  // --- Helper Functions ---

  function setLoading(loading, message = "") {
    if (loading) {
      spinnerElem.classList.remove("hidden");
      spinnerText.textContent = message;
      btnAnalyze.disabled = true;
    } else {
      spinnerElem.classList.add("hidden");
      btnAnalyze.disabled = currentImageBlob === null;
    }
  }

  function showAlert(message, type = "error") {
    alertBanner.textContent = message;
    alertBanner.className = `alert-banner ${type}`;
    alertBanner.classList.remove("hidden");
  }

  function hideAlert() {
    alertBanner.classList.add("hidden");
  }

  async function checkSystemStatus() {
    const statusText = document.getElementById("system-status-text");
    const statusDot = document.querySelector(".status-dot");
    try {
      const health = await PlantHealthAPI.checkHealth();
      if (health.status === "healthy" && health.model_loaded) {
        statusText.textContent = `Model Ready (${health.model_version.split("-")[0]})`;
        statusDot.style.backgroundColor = "#4caf50";
      } else {
        statusText.textContent = "Degraded / Offline";
        statusDot.style.backgroundColor = "#f44336";
      }
    } catch (_) {
      statusText.textContent = "Service Unavailable";
      statusDot.style.backgroundColor = "#f44336";
    }
  }

  function renderResults(data) {
    resultsPanel.classList.remove("hidden");

    // Health Status Badge & Color Theme
    const status = data.health_status; // "Healthy" | "Diseased" | "Uncertain"
    resHealthBadge.textContent = status;
    resHealthBadge.className = "badge";

    resConfCircle.className = "confidence-circle";
    resConfProgress.className = "progress-fill";
    resExplBox.className = "explanation-box";

    if (status === "Healthy") {
      resHealthBadge.classList.add("status-healthy");
      resConfCircle.classList.add("healthy");
      resConfProgress.classList.add("healthy");
      resExplBox.classList.add("healthy");
    } else if (status === "Diseased") {
      resHealthBadge.classList.add("status-diseased");
      resConfCircle.classList.add("diseased");
      resConfProgress.classList.add("diseased");
      resExplBox.classList.add("diseased");
    } else {
      resHealthBadge.classList.add("status-uncertain");
      resConfCircle.classList.add("uncertain");
      resConfProgress.classList.add("uncertain");
      resExplBox.classList.add("uncertain");
    }

    // Title & Crop
    resDiseaseName.textContent = data.disease;
    resCropTag.textContent = `Crop: ${data.crop}${data.severity ? ` • Severity: ${data.severity}` : ""}`;

    // Confidence
    const confVal = Math.round(data.confidence);
    resConfVal.textContent = `${confVal}%`;
    resConfBarText.textContent = `${data.confidence}% (Threshold: ${data.confidence_threshold}%)`;
    resConfProgress.style.width = `${Math.min(100, Math.max(5, confVal))}%`;

    // Explanation
    resExplText.textContent = data.explanation;
    if (data.crop_match_warning) {
      resExplText.textContent += ` Note: ${data.crop_match_warning}`;
    }

    // Top Candidates Probabilities
    resCandidatesList.innerHTML = "";
    if (data.top_candidates && data.top_candidates.length > 0) {
      data.top_candidates.forEach(cand => {
        const item = document.createElement("div");
        item.className = "candidate-item";
        item.innerHTML = `
          <span class="candidate-name">${cand.crop} &bull; ${cand.condition}</span>
          <span class="candidate-conf">${cand.confidence}%</span>
        `;
        resCandidatesList.appendChild(item);
      });
    }

    // Symptoms
    renderList(resSymptomsList, data.symptoms);

    // Causes
    if (data.causes) {
      resCausesText.textContent = data.causes;
      document.getElementById("res-causes-container").classList.remove("hidden");
    } else {
      document.getElementById("res-causes-container").classList.add("hidden");
    }

    // Preventive Measures
    renderList(resPreventiveList, data.preventive_measures);

    // Management Practices
    renderList(resManagementList, data.management_practices);

    // Next Steps
    renderList(resNextstepsList, data.next_steps);

    // Model Version
    resModelVersion.textContent = `Model: MobileNetV2 (${data.model_version})`;

    // Smooth Scroll to Results
    resultsPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function renderList(ulElem, items) {
    ulElem.innerHTML = "";
    if (!items || items.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No specific items recorded.";
      ulElem.appendChild(li);
      return;
    }
    items.forEach(it => {
      const li = document.createElement("li");
      li.textContent = it;
      ulElem.appendChild(li);
    });
  }

  // --- Dashboard Data Loader ---
  async function loadDashboardData() {
    try {
      const stats = await PlantHealthAPI.getStats();

      document.getElementById("metric-total-scans").textContent = stats.total_scans;
      document.getElementById("metric-healthy-plants").textContent = stats.healthy_plants;
      document.getElementById("metric-diseased-plants").textContent = stats.diseased_plants;
      document.getElementById("metric-uncertain-plants").textContent = stats.uncertain_scans;

      // Crop distribution bars
      const cropContainer = document.getElementById("crop-stats-container");
      cropContainer.innerHTML = "";
      const crops = stats.crop_distribution || {};
      const cropKeys = Object.keys(crops);
      if (cropKeys.length === 0) {
        cropContainer.innerHTML = '<p class="placeholder-text">No crop scans recorded yet.</p>';
      } else {
        const maxVal = Math.max(...Object.values(crops), 1);
        cropKeys.forEach(crop => {
          const count = crops[crop];
          const pct = Math.round((count / maxVal) * 100);
          const row = document.createElement("div");
          row.className = "stat-row";
          row.innerHTML = `
            <div class="stat-row-header">
              <span>${crop}</span>
              <span>${count} scan${count > 1 ? "s" : ""}</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width: ${pct}%;"></div>
            </div>
          `;
          cropContainer.appendChild(row);
        });
      }

      // Disease distribution bars
      const disContainer = document.getElementById("disease-stats-container");
      disContainer.innerHTML = "";
      const diseases = stats.disease_distribution || {};
      const disKeys = Object.keys(diseases);
      if (disKeys.length === 0) {
        disContainer.innerHTML = '<p class="placeholder-text">No disease conditions recorded yet.</p>';
      } else {
        const maxVal = Math.max(...Object.values(diseases), 1);
        disKeys.forEach(dis => {
          const count = diseases[dis];
          const pct = Math.round((count / maxVal) * 100);
          const row = document.createElement("div");
          row.className = "stat-row";
          row.innerHTML = `
            <div class="stat-row-header">
              <span>${dis}</span>
              <span>${count} occurrence${count > 1 ? "s" : ""}</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill diseased" style="width: ${pct}%;"></div>
            </div>
          `;
          disContainer.appendChild(row);
        });
      }

      // Recent Scans Table
      const tbody = document.getElementById("recent-scans-tbody");
      tbody.innerHTML = "";
      const recent = stats.recent_scans || [];
      if (recent.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center">No recent scans recorded.</td></tr>';
      } else {
        recent.forEach(scan => {
          const tr = document.createElement("tr");
          const dateStr = scan.timestamp ? new Date(scan.timestamp).toLocaleDateString() : "Recent";
          const thumbSrc = scan.image_url || "/static/images/placeholder_leaf.png";
          const statusClass = scan.health_status === "Healthy" ? "status-healthy" : (scan.health_status === "Diseased" ? "status-diseased" : "status-uncertain");

          tr.innerHTML = `
            <td><img src="${thumbSrc}" class="table-thumb" alt="${scan.crop}"></td>
            <td><strong>${scan.crop}</strong></td>
            <td>${scan.disease}</td>
            <td><span class="badge ${statusClass}">${scan.health_status}</span></td>
            <td>${scan.confidence}%</td>
            <td>${dateStr}</td>
          `;
          tr.style.cursor = "pointer";
          tr.addEventListener("click", () => openDetailModal(scan));
          tbody.appendChild(tr);
        });
      }
    } catch (err) {
      console.error("Dashboard data load error:", err);
    }
  }

  // --- Scan History Data Loader ---
  async function loadHistoryData(filterStatus = "") {
    const container = document.getElementById("history-list-container");
    container.innerHTML = '<p class="placeholder-text">Loading scan history...</p>';

    try {
      const res = await PlantHealthAPI.getHistory();
      let scans = res.scans || [];

      if (filterStatus) {
        scans = scans.filter(s => s.health_status.toLowerCase() === filterStatus.toLowerCase());
      }

      container.innerHTML = "";
      if (scans.length === 0) {
        container.innerHTML = '<p class="placeholder-text">No scans found matching current filters.</p>';
        return;
      }

      scans.forEach(scan => {
        const item = document.createElement("div");
        item.className = "history-item";

        const thumbSrc = scan.image_url || "/static/images/placeholder_leaf.png";
        const dateStr = scan.timestamp ? new Date(scan.timestamp).toLocaleString() : "Recent";
        const statusClass = scan.health_status === "Healthy" ? "status-healthy" : (scan.health_status === "Diseased" ? "status-diseased" : "status-uncertain");

        item.innerHTML = `
          <div class="history-item-left">
            <img src="${thumbSrc}" class="table-thumb" alt="${scan.crop}">
            <div class="history-item-info">
              <h4>${scan.crop} &bull; ${scan.disease}</h4>
              <p>${dateStr} &bull; Confidence: ${scan.confidence}% &bull; <span class="badge ${statusClass}">${scan.health_status}</span></p>
            </div>
          </div>
          <div class="history-actions">
            <button class="btn btn-outline btn-small btn-view">View Report</button>
            <button class="btn btn-outline btn-small btn-del" style="color:#c62828;">Delete</button>
          </div>
        `;

        item.querySelector(".btn-view").addEventListener("click", (e) => {
          e.stopPropagation();
          openDetailModal(scan);
        });

        item.querySelector(".btn-del").addEventListener("click", async (e) => {
          e.stopPropagation();
          if (confirm(`Delete scan record for ${scan.crop} (${scan.disease})?`)) {
            await PlantHealthAPI.deleteScan(scan.scan_id);
            loadHistoryData(filterStatus);
          }
        });

        item.addEventListener("click", () => openDetailModal(scan));
        container.appendChild(item);
      });
    } catch (err) {
      container.innerHTML = `<p class="placeholder-text text-red">Failed to load history: ${err.message}</p>`;
    }
  }

  function openDetailModal(scan) {
    modalTitle.textContent = `Diagnostic Report: ${scan.crop} - ${scan.disease}`;
    const statusClass = scan.health_status === "Healthy" ? "status-healthy" : (scan.health_status === "Diseased" ? "status-diseased" : "status-uncertain");
    const dateStr = scan.timestamp ? new Date(scan.timestamp).toLocaleString() : "N/A";

    modalBody.innerHTML = `
      <div style="display:flex; gap:1.25rem; align-items:flex-start; flex-wrap:wrap;">
        ${scan.image_url ? `<img src="${scan.image_url}" style="width:160px; height:160px; object-fit:cover; border-radius:12px; border:1px solid #e5e7eb;">` : ""}
        <div style="flex:1;">
          <span class="badge ${statusClass}">${scan.health_status}</span>
          <h3 style="font-size:1.3rem; font-weight:800; margin-top:0.25rem;">${scan.disease}</h3>
          <p style="color:#6b7280; font-size:0.85rem; font-weight:600;">Crop: ${scan.crop}</p>
          <p style="color:#6b7280; font-size:0.85rem;">Confidence Score: <strong>${scan.confidence}%</strong></p>
          <p style="color:#6b7280; font-size:0.8rem; margin-top:0.4rem;">Scanned: ${dateStr}</p>
          <p style="color:#9ca3af; font-size:0.75rem;">Model: ${scan.model_version}</p>
        </div>
      </div>

      <div class="advisory-section mt-4">
        <h4 class="section-heading">Symptoms:</h4>
        <ul class="bullet-list">
          ${(scan.symptoms || []).map(s => `<li>${s}</li>`).join("") || "<li>No symptoms recorded.</li>"}
        </ul>
      </div>

      <div class="advisory-section mt-4">
        <h4 class="section-heading highlight-green">Recommended Agricultural Practices:</h4>
        <ul class="bullet-list">
          ${(scan.recommendations || []).map(r => `<li>${r}</li>`).join("") || "<li>No recommendations recorded.</li>"}
        </ul>
      </div>

      ${scan.next_steps && scan.next_steps.length > 0 ? `
        <div class="advisory-section next-steps-box mt-4">
          <h4 class="section-heading">Immediate Next Steps:</h4>
          <ul class="bullet-list">
            ${scan.next_steps.map(ns => `<li>${ns}</li>`).join("")}
          </ul>
        </div>
      ` : ""}
    `;

    modalBackdrop.classList.remove("hidden");
  }
});

