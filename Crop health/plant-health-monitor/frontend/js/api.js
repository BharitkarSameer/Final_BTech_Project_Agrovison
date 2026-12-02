/**
 * frontend/js/api.js
 * ------------------
 * REST Client for the Plant Health Monitoring and Disease Detection API.
 */

const API_BASE = "";

const PlantHealthAPI = {
  /**
   * Health check to query service status and model metadata.
   */
  async checkHealth() {
    try {
      const resp = await fetch(`${API_BASE}/api/plant-health/health`);
      if (!resp.ok) throw new Error(`Health check failed: ${resp.status}`);
      return await resp.json();
    } catch (err) {
      console.error("Health check error:", err);
      return { status: "offline", model_loaded: false };
    }
  },

  /**
   * Submits plant leaf image for CNN analysis and recommendations.
   * @param {Blob|File} imageBlob
   * @param {string|null} cropHint
   * @param {string} userId
   */
  async analyzePlant(imageBlob, cropHint = null, userId = "farmer_guest") {
    const formData = new FormData();
    formData.append("file", imageBlob, "plant_leaf.jpg");
    if (cropHint) {
      formData.append("crop", cropHint);
    }
    formData.append("user_id", userId);

    const resp = await fetch(`${API_BASE}/api/plant-health/analyze`, {
      method: "POST",
      body: formData
    });

    if (!resp.ok) {
      let errorMsg = `Server error (${resp.status})`;
      try {
        const errJson = await resp.json();
        if (errJson.detail) errorMsg = errJson.detail;
      } catch (_) {}
      throw new Error(errorMsg);
    }

    return await resp.json();
  },

  /**
   * Retrieves paginated scan history.
   */
  async getHistory(userId = null, limit = 50, skip = 0) {
    const params = new URLSearchParams({ limit, skip });
    if (userId) params.append("user_id", userId);

    const resp = await fetch(`${API_BASE}/api/plant-health/history?${params.toString()}`);
    if (!resp.ok) throw new Error("Failed to fetch scan history");
    return await resp.json();
  },

  /**
   * Retrieves single scan detail by ID.
   */
  async getScan(scanId) {
    const resp = await fetch(`${API_BASE}/api/plant-health/history/${scanId}`);
    if (!resp.ok) throw new Error(`Scan not found (${resp.status})`);
    return await resp.json();
  },

  /**
   * Deletes a scan record.
   */
  async deleteScan(scanId) {
    const resp = await fetch(`${API_BASE}/api/plant-health/history/${scanId}`, {
      method: "DELETE"
    });
    if (!resp.ok) throw new Error("Failed to delete scan record");
    return await resp.json();
  },

  /**
   * Retrieves aggregate dashboard metrics.
   */
  async getStats() {
    const resp = await fetch(`${API_BASE}/api/plant-health/stats`);
    if (!resp.ok) throw new Error("Failed to fetch monitoring statistics");
    return await resp.json();
  }
};

window.PlantHealthAPI = PlantHealthAPI;

