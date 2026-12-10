/*
 * Reply sign-language coverage demo.
 * This is intentionally NOT a translator: SIGNBANK currently has no licensed,
 * verified Egyptian Sign Language video/animation clips. Banking vocabulary
 * matches below are text glossary hits only and never count as supported signs.
 */
(() => {
  const BANK_TERMS = {
    ar: new Map([
      ['رصيد', 'balance'], ['تحويل', 'transfer'], ['كارت', 'card'], ['ايقاف', 'block'],
      ['سحب', 'withdrawal'], ['ايداع', 'deposit'], ['قرض', 'loan'], ['توقيع', 'signing'],
    ]),
    en: new Map([
      ['balance', 'balance'], ['transfer', 'transfer'], ['card', 'card'], ['block', 'block'],
      ['withdrawal', 'withdrawal'], ['withdraw', 'withdrawal'], ['deposit', 'deposit'],
      ['loan', 'loan'], ['sign', 'signing'], ['signing', 'signing'],
    ]),
  };

  function normalize(word) {
    return word.normalize('NFKC').toLowerCase()
      .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
      .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه');
  }

  function lookupBankTerm(key) {
    const candidates = [key];
    if (key.startsWith('و')) candidates.push(key.slice(1));
    for (const candidate of [...candidates]) {
      if (candidate.startsWith('ال')) candidates.push(candidate.slice(2));
    }
    for (const candidate of candidates) {
      const concept = BANK_TERMS.ar.get(candidate) || BANK_TERMS.en.get(candidate);
      if (concept) return concept;
    }
    return null;
  }

  function inspect(text) {
    const words = text.match(/[\p{L}\p{N}]+/gu) || [];
    const seen = new Set();
    const unique = words.filter((word) => {
      const key = normalize(word);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    const matches = [];
    const unmatched = [];
    for (const word of unique) {
      const key = normalize(word);
      const concept = lookupBankTerm(key);
      if (concept) matches.push({ word, concept });
      else unmatched.push(word);
    }
    return { totalWords: words.length, matches, unmatched, signedClips: [] };
  }

  window.ReplySignDemo = { inspect };
})();
