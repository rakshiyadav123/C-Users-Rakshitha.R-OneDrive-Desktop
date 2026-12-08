/* Browser speech: speaking (SpeechSynthesis) and listening (SpeechRecognition).
   Works best in Chrome / Edge. Kannada voices depend on the language packs installed in Windows. */
const Voice = {
  lang() { return localStorage.getItem('lang') || 'en'; },
  voices() { return ('speechSynthesis' in window) ? speechSynthesis.getVoices() : []; },
  hasKannadaVoice() { return this.voices().some(v => v.lang.toLowerCase().startsWith('kn')); },
  speak(text, lang) {
    if (!('speechSynthesis' in window)) return false;
    lang = lang || this.lang();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === 'kn' ? 'kn-IN' : 'en-IN';
    const v = this.voices().find(x => x.lang.toLowerCase().startsWith(lang));
    if (v) u.voice = v;
    speechSynthesis.cancel(); speechSynthesis.speak(u);
    return true;
  },
  supported() { return !!(window.SpeechRecognition || window.webkitSpeechRecognition); },
  listen(onResult, onError, langOverride) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { onError('unsupported'); return null; }
    const r = new SR();
    r.lang = (langOverride || this.lang()) === 'kn' ? 'kn-IN' : 'en-IN';
    r.interimResults = false; r.maxAlternatives = 4;
    r.onresult = e => onResult([...e.results[0]].map(a => a.transcript));
    r.onerror = e => onError(e.error);
    r.onnomatch = () => onError('no-speech');
    try { r.start(); } catch (e) { onError('start-failed'); }
    return r;
  },
  errorText(code) {
    const kn = this.lang() === 'kn';
    const m = {
      'not-allowed': ['ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ನಿರಾಕರಿಸಲಾಗಿದೆ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಅನುಮತಿ ನೀಡಿ ಅಥವಾ ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Microphone permission denied. Allow it in the browser, or choose manually.'],
      'service-not-allowed': ['ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ನಿರಾಕರಿಸಲಾಗಿದೆ.', 'Microphone permission denied.'],
      'unsupported': ['ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ ಇಲ್ಲ. Chrome ಅಥವಾ Edge ಬಳಸಿ, ಅಥವಾ ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Voice recognition is not supported in this browser. Use Chrome or Edge, or choose manually.'],
      'no-speech': ['ಧ್ವನಿ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ ಅಥವಾ ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Could not hear you. Try again or choose manually.'],
      'audio-capture': ['ಮೈಕ್ರೊಫೋನ್ ಕಂಡುಬಂದಿಲ್ಲ.', 'No microphone found.'],
      'network': ['ಧ್ವನಿ ಸೇವೆಗೆ ಇಂಟರ್ನೆಟ್ ಬೇಕು.', 'Speech recognition needs an internet connection.'],
    }[code] || ['ಧ್ವನಿ ಗುರುತಿಸಲಾಗಲಿಲ್ಲ. ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ.', 'Voice recognition failed (' + code + '). Choose manually.'];
    return kn ? m[0] : m[1];
  }
};
if ('speechSynthesis' in window) speechSynthesis.onvoiceschanged = () => {};
