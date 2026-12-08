/* Browser geolocation. To use a real GPS later, replace getLocation() only. */
function getLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject({ code: 'unsupported' });
    navigator.geolocation.getCurrentPosition(
      p => resolve({ lat: p.coords.latitude, lon: p.coords.longitude, accuracy: p.coords.accuracy }),
      e => reject({ code: e.code === 1 ? 'denied' : e.code === 3 ? 'timeout' : 'unavailable' }),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 });
  });
}
function locationErrorText(code, kn) {
  const m = {
    denied: ['ಸ್ಥಳದ ಅನುಮತಿ ನಿರಾಕರಿಸಲಾಗಿದೆ. ಕೈಯಾರೆ ನಿಲ್ದಾಣ ಆಯ್ಕೆ ಮಾಡಿ.', 'Location permission denied. Please choose the stop manually.'],
    timeout: ['ಸ್ಥಳ ಪಡೆಯಲು ಸಮಯ ಮೀರಿದೆ. ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Location timed out. Please choose manually.'],
    unavailable: ['ಸ್ಥಳ ಲಭ್ಯವಿಲ್ಲ. ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Location is not available. Please choose manually.'],
    unsupported: ['ಈ ಬ್ರೌಸರ್ ಸ್ಥಳವನ್ನು ಬೆಂಬಲಿಸುವುದಿಲ್ಲ.', 'This browser does not support location.'],
  }[code] || ['ಸ್ಥಳ ದೋಷ.', 'Location error.'];
  return kn ? m[0] : m[1];
}
