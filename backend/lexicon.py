"""Turns recognised LETTERS into a bank request.

Many Arabic sign models output one letter at a time. This module joins the
letters into a word and matches it (with spelling tolerance) against a small
list of banking words. The reply is a sentence template WITHOUT any amount,
and the user must still confirm it on screen.
"""
import difflib
import re

BANK_WORDS = {
    'رصيد': {'ar': 'عايز أعرف رصيد حسابي.', 'en': 'I want to check my balance.'},
    'تحويل': {'ar': 'عايز أعمل تحويل لحساب تاني.', 'en': 'I want to make a transfer.'},
    'كارت': {'ar': 'عندي مشكلة في الكارت بتاعي.', 'en': 'I have a problem with my card.'},
    'ايقاف': {'ar': 'عايز أوقف الكارت بتاعي.', 'en': 'I want to block my card.'},
    'سحب': {'ar': 'عايز أسحب فلوس.', 'en': 'I want to withdraw money.'},
    'ايداع': {'ar': 'عايز أودع فلوس.', 'en': 'I want to deposit money.'},
    'قرض': {'ar': 'عايز أسأل عن قرض.', 'en': 'I want to ask about a loan.'},
    'توقيع': {'ar': 'عايز أوقع على مستند.', 'en': 'I want to sign a document.'},
}

_TASHKEEL = re.compile('[ً-ْـ]')
_MAP = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ى': 'ي', 'ة': 'ه'})


def normalize(text):
    return _TASHKEEL.sub('', text).translate(_MAP).strip()


def letters_to_text(letters, lang='ar', cutoff=0.7):
    """Return (text, confidence, matched). Unmatched input is returned as typed letters with confidence 0."""
    word = normalize(''.join(letters))
    if not word:
        return '', 0.0, False
    keys = {normalize(k): k for k in BANK_WORDS}
    found = difflib.get_close_matches(word, list(keys), n=1, cutoff=cutoff)
    if not found:
        return word, 0.0, False
    ratio = difflib.SequenceMatcher(None, word, found[0]).ratio()
    return BANK_WORDS[keys[found[0]]][lang], round(ratio, 2), True
