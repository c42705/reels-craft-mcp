"""Caption pagination for 9:16 reels (educativo / energico styles)."""

from __future__ import annotations

from typing import Any, Callable, Optional

# Words that should not end a page when they can move to the next.
_TAIL_WORDS = frozenset({
    "el", "la", "los", "las", "un", "una", "unos", "unas",
    "de", "del", "en", "con", "por", "para", "sin", "sobre", "entre",
    "y", "e", "o", "u", "ni", "que", "pero", "aunque", "si", "porque",
    "al", "se", "lo", "le", "me", "te", "nos", "su", "sus",
    "este", "esta", "ese", "esa", "aquel", "aquella",
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "with",
    "and", "or", "but", "if", "that", "than", "as", "by", "from",
    "it", "is", "be", "are", "was", "were", "been",
})

_SENTENCE_END = frozenset({".", "!", "?", "…"})
_MAX_CHARS = 20
_MAX_LINES = 2


def _ends_sentence(text: str) -> bool:
    stripped = text.rstrip()
    return bool(stripped) and stripped[-1] in _SENTENCE_END


def _build_lines(page_words: list[dict[str, Any]], fits: Optional[Callable[[str], bool]] = None, max_lines: int = _MAX_LINES) -> list[str] | None:
    """Try to fit *page_words* into ≤ ``max_lines`` lines of ≤ 20 chars each.

    Returns the list of lines, or ``None`` when the words cannot fit.
    """
    lines: list[str] = []
    current: list[str] = []
    current_len = 0

    for w in page_words:
        w_text = w["word"]
        w_len = len(w_text)

        if current:
            new_len = current_len + 1 + w_len
        else:
            new_len = w_len

        too_wide = fits is not None and not fits(" ".join(current + [w_text]))
        if (new_len > _MAX_CHARS or too_wide) and current:
            lines.append(" ".join(current))
            if len(lines) >= max_lines:
                return None
            current = [w_text]
            current_len = w_len
        else:
            current.append(w_text)
            current_len = new_len

    if current:
        lines.append(" ".join(current))

    return lines if len(lines) <= max_lines else None


def paginate(
    words: list[dict[str, Any]], style: str = "educativo", fits_line: Optional[Callable[[str], bool]] = None,
    one_line: Optional[Callable[[float], bool]] = None,
) -> list[dict[str, Any]]:
    """Split *words* into caption pages following the given *style* rules.

    ``educativo``: up to 4 words per page, mixed case.
    ``energico``: up to 3 words per page, uppercased.
    ``one_line(start)``: True where objects stand right above the captions and a second line would cover them.
    """
    if not words:
        return []

    max_words = 4 if style == "educativo" else 3
    # fits_line measures the line as it will be drawn (uppercase in energico).
    fits = (lambda line: fits_line(line.upper() if style == "energico" else line)) if fits_line else None
    pages: list[dict[str, Any]] = []
    i = 0
    n = len(words)

    while i < n:
        page_words: list[dict[str, Any]] = []
        max_lines = 1 if one_line and one_line(words[i]["start"]) else _MAX_LINES
        closed = False  # ended by punctuation or a pause: keep it whole

        for j in range(i, n):
            w = words[j]
            if one_line and one_line(w["start"]):  # the page may begin before the objects arrive
                max_lines = 1

            # Word-count limit
            if len(page_words) >= max_words:
                break

            # Check if adding this word still fits in ≤ 2 lines
            candidate = page_words + [w]
            if page_words and _build_lines(candidate, fits, max_lines) is None:
                break

            page_words.append(w)

            # Sentence-ending punctuation → new page
            if _ends_sentence(w["word"]):
                closed = True
                break

            # A comma closes the idea: the next phrase starts its own page. A lone word that opens a sentence
            # ("Comment, DATA") stays with what follows
            tail = len(page_words) > 1 or i > 0 and words[i - 1]["word"].rstrip()[-1:] not in {*_SENTENCE_END, ",", ";", ":"}
            if tail and w["word"].rstrip()[-1:] in (",", ";", ":"):
                closed = True
                break

            # Gap > 0.5 s → new page
            if j + 1 < n:
                gap = words[j + 1]["start"] - w["end"]
                if gap > 0.5:
                    closed = True
                    break

        # Tail-word rule: don't leave an article/preposition/conjunction
        # as the last word when it can move to the next page.
        if not closed and i + len(page_words) < n:
            keep = len(page_words)
            while keep > 1 and page_words[keep - 1]["word"].lower().strip() in _TAIL_WORDS:
                keep -= 1
            if page_words[keep - 1]["word"].lower().strip() not in _TAIL_WORDS:
                page_words = page_words[:keep]

        # Build text
        lines = _build_lines(page_words, fits)
        if lines is None:
            # Should not happen, but fall back to one word per line
            lines = [w["word"] for w in page_words]

        text = "\n".join(lines)
        if style == "energico":
            text = text.upper()

        start = page_words[0]["start"]
        end = page_words[-1]["end"]

        # Minimum 0.2 s duration, but don't overlap the next page
        next_idx = i + len(page_words)
        if next_idx < n:
            next_start = words[next_idx]["start"]
            end = max(end, start + 0.2)
            if end > next_start:
                end = next_start
        else:
            end = max(end, start + 0.2)

        pages.append({
            "text": text,
            "start": start,
            "end": end,
            "words": page_words,
        })

        i = next_idx

    return pages
