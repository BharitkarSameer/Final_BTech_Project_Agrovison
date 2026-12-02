/**
 * frontend/js/camera.js
 * ---------------------
 * Browser MediaDevices Camera Controller for Mobile and Desktop.
 * - Requests rear camera ('environment') on mobile devices.
 * - Provides live video preview and snapshot capture via HTML5 Canvas.
 * - Handles camera permissions and fallback to file upload.
 */

class CameraController {
  constructor(videoElement, canvasElement, previewElement, guideElement) {
    this.video = videoElement;
    this.canvas = canvasElement;
    this.preview = previewElement;
    this.guide = guideElement;
    this.stream = null;
    this.isStreaming = false;
  }

  /**
   * Starts camera stream with rear camera preference on mobile.
   */
  async start() {
    if (this.isStreaming) return;

    // Constraints preferring rear environment camera
    const constraintsList = [
      {
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1920, min: 640 },
          height: { ideal: 1080, min: 480 }
        },
        audio: false
      },
      {
        video: { facingMode: "user" },
        audio: false
      },
      {
        video: true,
        audio: false
      }
    ];

    let lastError = null;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("Camera API (getUserMedia) is not supported in this browser environment. Please use image upload.");
    }

    for (const constraints of constraintsList) {
      try {
        this.stream = await navigator.mediaDevices.getUserMedia(constraints);
        this.video.srcObject = this.stream;
        await this.video.play();
        this.isStreaming = true;

        // UI state
        this.video.classList.remove("hidden");
        this.preview.classList.add("hidden");
        this.guide.classList.remove("hidden");
        return true;
      } catch (err) {
        lastError = err;
        // Continue to fallback constraint
      }
    }

    let errMsg = "Unable to access device camera.";
    if (lastError && lastError.name === "NotAllowedError") {
      errMsg = "Camera permission was denied. Please allow camera permissions in your browser or use the Upload Photo option.";
    } else if (lastError && lastError.name === "NotFoundError") {
      errMsg = "No camera hardware detected on this device. Please use the Upload Photo option.";
    }
    throw new Error(errMsg);
  }

  /**
   * Stops camera stream and releases media hardware.
   */
  stop() {
    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop());
      this.stream = null;
    }
    this.isStreaming = false;
    this.video.srcObject = null;
  }

  /**
   * Captures the current video frame into an image Blob (JPEG).
   */
  capture() {
    if (!this.isStreaming) {
      throw new Error("Camera stream is not active.");
    }

    const width = this.video.videoWidth || 640;
    const height = this.video.videoHeight || 480;

    this.canvas.width = width;
    this.canvas.height = height;

    const ctx = this.canvas.getContext("2d");
    ctx.drawImage(this.video, 0, 0, width, height);

    return new Promise((resolve, reject) => {
      this.canvas.toBlob((blob) => {
        if (!blob) {
          reject(new Error("Failed to capture image frame from camera."));
          return;
        }

        // Show captured image preview and freeze viewfinder
        const previewUrl = URL.createObjectURL(blob);
        this.preview.src = previewUrl;
        this.preview.classList.remove("hidden");
        this.video.classList.add("hidden");
        this.guide.classList.add("hidden");

        this.stop();
        resolve(blob);
      }, "image/jpeg", 0.95);
    });
  }

  /**
   * Resets preview and restarts camera.
   */
  async retake() {
    this.preview.classList.add("hidden");
    this.preview.src = "";
    await this.start();
  }

  /**
   * Displays an uploaded file in the preview frame.
   */
  showImagePreview(file) {
    this.stop();
    const previewUrl = URL.createObjectURL(file);
    this.preview.src = previewUrl;
    this.preview.classList.remove("hidden");
    this.video.classList.add("hidden");
    this.guide.classList.add("hidden");
  }
}

window.CameraController = CameraController;

