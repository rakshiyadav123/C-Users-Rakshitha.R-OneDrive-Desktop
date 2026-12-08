/* Laptop camera helpers used for QR scanning and face capture. */
const Cam = {
  stream: null,
  async start(video, kn) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      throw new Error(kn ? 'ಕ್ಯಾಮೆರಾ ಬೆಂಬಲಿತವಿಲ್ಲ (http://127.0.0.1 ಬಳಸಿ).' : 'Camera not supported (open http://127.0.0.1:5000).');
    try {
      this.stop();
      this.stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      video.srcObject = this.stream; await video.play();
    } catch (e) {
      throw new Error(kn ? 'ಕ್ಯಾಮೆರಾ ಲಭ್ಯವಿಲ್ಲ ಅಥವಾ ಅನುಮತಿ ನಿರಾಕರಿಸಲಾಗಿದೆ.' : 'Camera unavailable or permission denied.');
    }
  },
  stop() { if (this.stream) { this.stream.getTracks().forEach(t => t.stop()); this.stream = null; } },
  frame(video) {
    const c = document.createElement('canvas');
    c.width = video.videoWidth || 640; c.height = video.videoHeight || 480;
    c.getContext('2d').drawImage(video, 0, 0, c.width, c.height);
    return c.toDataURL('image/jpeg', 0.9);
  }
};
