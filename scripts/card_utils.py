"""Shared helpers for Gaokao Anki flashcard scripts."""

import hashlib
import html
import re
import zlib
from typing import Dict, List, Optional, Tuple


SUBJECT_PREFIX_RE = re.compile(r'^\s*\[([^\-\]\s]+)(?:-([^\]]+))?\]\s*')
CLOZE_RE = re.compile(r'\{\{c\d+::(.*?)(?:::(.*?))?\}\}', re.DOTALL)
HTML_TAG_RE = re.compile(r'<[^>]+>')
SOUND_TAG_RE = re.compile(r'\[sound:([^\]]+)\]')
IMG_SRC_RE = re.compile(r'<img\b[^>]*\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)
MATHJAX_INLINE_RE = re.compile(r'\\\((.*?)\\\)', re.DOTALL)
MATHJAX_DISPLAY_RE = re.compile(r'\$\$(.*?)\$\$', re.DOTALL)
TIP_LINE_RE = re.compile(r'(?:<small>|&lt;small&gt;)\s*💡.*?(?:</small>|&lt;/small&gt;)', re.DOTALL | re.IGNORECASE)
ESCAPED_TAG_RE = re.compile(r'&lt;/?(?:b|font|br|small|img|div|span|p|ul|li|ol)\b', re.IGNORECASE)
BOILERPLATE_LABEL_RE = re.compile(
    r'【(?:答案|重点字|全句译文|语法考点|英文表达|中文释义|例句助记|填空|核心考点与纠错填空)】|（判断并纠错）'
)


def deterministic_id(name: str) -> int:
    """Return a deterministic positive 31-bit integer ID from a string."""
    val = zlib.crc32(name.encode('utf-8')) & 0x7FFFFFFF
    return val if val != 0 else 1


def deterministic_guid(deck: str, text: str, card_type: str = 'cloze') -> str:
    """Return a stable note GUID based on normalized card identity."""
    semantic = strip_for_semantic(text)['clean_text']
    payload = f"{card_type}||{deck.strip()}||{semantic}"
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]


def sanitize_tags(tags) -> List[str]:
    """Normalize tags from string or iterable into valid space-free Anki tag tokens."""
    if not tags:
        return []
    if isinstance(tags, str):
        raw_items = tags.split()
    else:
        raw_items = []
        for item in tags:
            if item:
                raw_items.extend(str(item).split())
    seen = set()
    cleaned = []
    for tag in raw_items:
        token = re.sub(r'\s+', '_', tag.strip())
        if token and token not in seen:
            seen.add(token)
            cleaned.append(token)
    return cleaned


def extract_media_refs(text: str) -> Tuple[List[str], List[str]]:
    """Return (image_filenames, sound_filenames) referenced in card HTML."""
    imgs = IMG_SRC_RE.findall(text or '')
    sounds = SOUND_TAG_RE.findall(text or '')
    return imgs, sounds


def strip_html(text: str) -> str:
    """Strip HTML tags and sound markers and unescape HTML entities."""
    s = SOUND_TAG_RE.sub('', text or '')
    s = re.sub(r'<br\s*/?>', ' ', s, flags=re.IGNORECASE)
    s = HTML_TAG_RE.sub('', s)
    s = html.unescape(s)
    return re.sub(r'\s+', ' ', s).strip()


def strip_for_semantic(text: str, deck: str = '') -> Dict[str, object]:
    """Normalize card text into clean semantic text, stem, cloze answers, and subject."""
    raw = text or ''
    subject = ''
    module = ''
    m = SUBJECT_PREFIX_RE.match(raw)
    if m:
        subject = m.group(1).strip()
        module = (m.group(2) or '').strip()
        body = raw[m.end():]
    else:
        body = raw

    if not subject and deck:
        parts = [p.strip() for p in deck.split('::') if p.strip()]
        if len(parts) >= 2 and parts[0] == '高考':
            subject = parts[1]
        elif parts:
            subject = parts[0]

    # Remove trailing tip line (even if HTML-escaped) and boilerplate section labels
    body_no_tip = TIP_LINE_RE.sub('', body)
    answers = [strip_html(g[0]) for g in CLOZE_RE.findall(body_no_tip)]
    clean_no_cloze = CLOZE_RE.sub(lambda match: match.group(1), body_no_tip)
    clean_text = BOILERPLATE_LABEL_RE.sub(' ', strip_html(clean_no_cloze))
    clean_text = re.sub(r'\s+', ' ', clean_text).strip()
    stem_only = BOILERPLATE_LABEL_RE.sub(' ', strip_html(CLOZE_RE.sub(' [___] ', body_no_tip)))
    stem_only = re.sub(r'\s+', ' ', stem_only).strip()

    return {
        'subject': subject,
        'module': module,
        'clean_text': clean_text,
        'stem_text': stem_only,
        'cloze_answers': [a for a in answers if a],
    }


def validate_card_text(text: str, extra: str = '', check_single_line: bool = False) -> List[str]:
    """Return validation error messages for a card's text and extra fields."""
    errors: List[str] = []
    combined = f"{text}\n{extra}" if extra else text

    if check_single_line and ('\n' in text or '\r' in text):
        errors.append("Card body contains raw newline characters (must use <br> for .txt import).")

    if ESCAPED_TAG_RE.search(combined):
        errors.append("Found HTML-escaped tags (&lt;b&gt;, &lt;br&gt;, etc.) instead of raw HTML.")

    # Check cloze nested inside MathJax \(...\) or $$...$$
    for regex, label in ((MATHJAX_INLINE_RE, r'\(...\)'), (MATHJAX_DISPLAY_RE, '$$...$$')):
        for match in regex.finditer(combined):
            if re.search(r'\{\{c\d+::', match.group(1)):
                errors.append(
                    f"Cloze deletion {{c1::...}} is nested inside {label}; move full MathJax inside the cloze."
                )

    # Check bare \ce{...} outside MathJax delimiters
    stripped_math = MATHJAX_DISPLAY_RE.sub(' ', MATHJAX_INLINE_RE.sub(' ', combined))
    if r'\ce{' in stripped_math:
        errors.append(r"Found bare \ce{...} outside \(...\) or $$...$$ delimiters.")

    # Check '}}}' collision where inner text ends with '}' directly against '}}'
    for match in CLOZE_RE.finditer(combined):
        inner = match.group(1)
        hint = match.group(2)
        tail = hint if hint is not None else inner
        if tail.endswith('}'):
            errors.append(
                "Cloze ends with '}}}' without a space before '}}'; add a trailing space inside the cloze."
            )

    # Check cloze inside 💡提示
    for tip_match in TIP_LINE_RE.finditer(combined):
        if re.search(r'\{\{c\d+::', tip_match.group(0)):
            errors.append("Found {{c1::...}} inside 💡提示; hints must stay outside clozes.")

    return errors


def load_cards_json(path: str) -> List[dict]:
    """Load a cards JSON file supporting UTF-8 with or without BOM."""
    import json
    with open(path, 'r', encoding='utf-8-sig') as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {path}, got {type(data).__name__}.")
    return data


def save_cards_json(path: str, cards: List[dict]) -> None:
    """Write cards list to formatted UTF-8 JSON."""
    import json
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(cards, f, ensure_ascii=False, indent=2)
