/* AI INTEGRATION (AI teammate edits this file)
   recognize(video, lang, signal) -> Promise<{text, confidence 0..1}> */
(() => {
  const SAMPLES = [
    { ar: 'عايز أعرف رصيد حسابي.', en: 'I want to check my balance.', confidence: 0.95 },
    { ar: 'الكارت بتاعي ضاع، وقفوه من فضلكم.', en: 'I lost my card. Please block it.', confidence: 0.9 },
    { ar: 'عايز أحول ٥٠٠ جنيه.', en: 'I want to transfer 500 EGP.', confidence: 0.72 },
  ];
  let next = 0;
  window.Recognizer = {
    recognize(video, lang, signal) {
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          const s = SAMPLES[next++ % SAMPLES.length];
          resolve({ text: s[lang], confidence: s.confidence });
        }, 1500);
        signal.addEventListener('abort', () => { clearTimeout(timer); reject(new DOMException('', 'AbortError')); });
      });
    },
  };
})();
