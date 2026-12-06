/* AI HOOK on the browser side.
   recognize(video, lang, signal) -> Promise<{ text, confidence, simulated }>
   - Signed-in user + backend running: grabs FRAMES camera frames (one every GAP_MS) and sends
     them together to POST /api/recognize. Letters need time, so one frame is not enough.
     The model lives on the server: see backend/recognizer.py.
   - Otherwise: local sample sentences, so the demo works without a server. */
(() => {
  const SAMPLES = [
    { ar: 'عايز أعرف رصيد حسابي.', en: 'I want to check my balance.', confidence: 0.95 },
    { ar: 'الكارت بتاعي ضاع، وقفوه من فضلكم.', en: 'I lost my card. Please block it.', confidence: 0.9 },
    { ar: 'عايز أحول فلوس.', en: 'I want to transfer money.', confidence: 0.72 },
  ];
  let next = 0;
  const FRAMES = 12, GAP_MS = 500;          // about 6 seconds of signing

  function grabFrame(video) {
    if (!video.videoWidth) throw new Error('nocamera');
    const w = Math.min(640, video.videoWidth);
    const h = Math.round((video.videoHeight * w) / video.videoWidth);
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    canvas.getContext('2d').drawImage(video, 0, 0, w, h);
    return canvas.toDataURL('image/jpeg', 0.7);
  }

  function pause(ms, signal) {
    return new Promise((resolve, reject) => {
      const done = setTimeout(resolve, ms);
      signal.addEventListener('abort', () => { clearTimeout(done); reject(new DOMException('', 'AbortError')); }, { once: true });
    });
  }

  async function grabFrames(video, signal) {
    const frames = [];
    for (let i = 0; i < FRAMES; i++) {
      frames.push(grabFrame(video));           // throws 'nocamera' if the camera is off
      if (i < FRAMES - 1) await pause(GAP_MS, signal);
    }
    return frames;
  }

  function local(lang, signal) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        const s = SAMPLES[next++ % SAMPLES.length];
        resolve({ text: s[lang], confidence: s.confidence, simulated: true });
      }, 1500);
      signal.addEventListener('abort', () => { clearTimeout(timer); reject(new DOMException('', 'AbortError')); });
    });
  }

  window.Recognizer = {
    async recognize(video, lang, signal) {
      if (window.App?.user && (await Api.isLive())) {
        return Api.recognizeFrames(await grabFrames(video, signal), lang, signal);
      }
      return local(lang, signal);
    },
  };
})();
