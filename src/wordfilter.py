import re
import unicodedata

# Common character swaps used to dodge filters (l33tspeak).
_LEET = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b",
    "@": "a", "$": "s", "!": "i", "|": "i", "+": "t",
})

# A run of 3+ single characters separated by spaces/punctuation: "f u c k", "f.u.c.k"
_SPACED = re.compile(r"\b(?:\w[\W_]+){2,}\w\b")


def _normalize(text: str, leet: bool = False) -> str:
    """Lowercase, strip accents, optionally undo l33tspeak, join spaced-out letters."""
    s = unicodedata.normalize("NFKD", text or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).casefold()
    if leet:
        s = s.translate(_LEET)
    s = _SPACED.sub(lambda m: re.sub(r"[\W_]+", "", m.group(0)), s)
    return re.sub(r"[\W_]+", " ", s).strip()


def _pattern(word: str):
    """Build a whole-word regex. Each letter may repeat ("fuuuck"); a trailing *
    matches any word ending ("word*" also catches "wordy", "wording")."""
    w = _normalize(word.rstrip("*"))
    if not w:
        return None
    body = r"\s+".join("".join(re.escape(c) + "+" for c in part) for part in w.split())
    tail = r"\w*" if word.endswith("*") else ""
    return rf"(?<!\w){body}{tail}(?!\w)"


class WordFilter:
    """Drops whole messages that contain any configured word or phrase."""

    def __init__(self, words=None):
        pats = [p for p in (_pattern(w) for w in (words or []) if isinstance(w, str)) if p]
        self._re = re.compile("|".join(pats)) if pats else None

    def __bool__(self):
        return self._re is not None

    def blocked(self, text: str) -> bool:
        if not self._re or not text:
            return False
        # Check with and without l33t mapping: "sh1t" needs it, "word!" must not become "wordi".
        return any(self._re.search(_normalize(text, leet)) for leet in (False, True))
