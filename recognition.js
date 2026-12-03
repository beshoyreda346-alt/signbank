/* =============================================================
   AI INTEGRATION LAYER  (the AI teammate edits this file)

   Contract:
     Recognizer.recognize(videoElement, abortSignal)
       -> Promise<{ text: string, confidence: number (0 to 1) }>

   Replace the mock body with one of:
     a) an in-browser model reading frames from videoElement, or
     b) frames / landmarks sent to a server over fetch or WebSocket.
   Stop work when abortSignal fires. Tell users before any video
   leaves their device.
   ============================================================= */
(() => {
  const SAMPLES = [
    { text: 'I want to check my account balance.', confidence: 0.96 },
    { text: 'I lost my bank card. Please block it.', confidence: 0.91 },
    { text: 'I want to transfer 500 EGP to another account.', confidence: 0.72 },
    { text: 'I want to open a savings account.', confidence: 0.88 },
  ];
  let next = 0;

  window.Recognizer = {
    recognize(video, signal) {
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => resolve({ ...SAMPLES[next++ % SAMPLES.length] }), 2000);
        signal?.addEventListener('abort', () => {
          clearTimeout(timer);
          reject(new DOMException('Cancelled', 'AbortError'));
        });
      });
    },
  };
})();
