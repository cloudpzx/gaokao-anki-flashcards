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
ESCAPED_TAG_RE = re.compile(r'&lt;/?(?:b|font|br|small|sub|sup|img|div|span|p|ul|li|ol)\b', re.IGNORECASE)
SUB_SUP_BLOCK_RE = re.compile(r'<(?:sub|sup)\b[^>]*>.*?</(?:sub|sup)>', re.DOTALL | re.IGNORECASE)
PLAIN_CHEM_FORMULA_RE = re.compile(
    r'(?<![A-Za-z_])(?:'
    r'[A-Z][a-z]?\d+(?:[A-Z][a-z]?\d*)+(?:\d*[+-])?'
    r'|[A-Z][a-z]?(?:[A-Z][a-z]?)+\d+(?:\d*[+-])?'
    r'|\([A-Z][A-Za-z0-9]*\)\d+'
    r'|(?:H|O|N|F|Cl|Br|I|S)2(?![A-Za-z0-9])'
    r'|(?:Fe|Cu|Zn|Mg|Ca|Al|Ba|Ag|Au|Mn|Cr|NH4|OH|SO4|CO3|NO3|PO4|HCO3|MnO4|ClO)\^?\d*[+-](?![A-Za-z0-9])'
    r')'
    r'|(?<=[\s+])\d*e-(?=[\s=]|$)'
    r'|(?<![A-Za-z0-9])[vn]_[A-Z][a-z]?\d+'
)
PLAIN_CARET_CHARGE_RE = re.compile(r'[A-Za-z0-9\]]\^[1-9]?[+-]')
NON_CHEM_TOKENS = {'MP3', 'MP4', 'CD4', 'CD8', 'UTF8', 'MD5', 'SHA1', 'SHA256', 'HTML5', 'CSS3'}
BOILERPLATE_LABEL_RE = re.compile(
    r'【(?:答案|重点字|全句译文|语法考点|英文表达|中文释义|例句助记|填空|核心考点与纠错填空)】|（判断并纠错）'
)
VOCAB_MODULE_KEYWORDS = ('词汇', '短语', '单词', '词组', '熟词生义')
VOCAB_HIGHLIGHT_RE = re.compile(
    r'(?:<font[^>]*>\s*<b>(.*?)</b>\s*</font>|<b>\s*<font[^>]*>(.*?)</font>\s*</b>|<b>(.*?)</b>)',
    re.IGNORECASE | re.DOTALL,
)
EXAMPLE_SEGMENT_RE = re.compile(
    r'(<b>\s*【例句助记】\s*</b>\s*)(.*?)(?=<br\s*/?>|$)',
    re.IGNORECASE | re.DOTALL,
)
MEANING_SEGMENT_RE = re.compile(
    r'<b>\s*【中文释义】\s*</b>\s*(.*?)(?=<br\s*/?>|$)',
    re.IGNORECASE | re.DOTALL,
)
GENERIC_VOCAB_TAGS = {'手写词汇', '高频词汇', '词汇', '英语', '英语词汇'}

_IRREGULAR_VOCAB_FORMS = {
    'be': ['be', 'am', 'is', 'are', 'was', 'were', 'been', 'being'],
    'have': ['have', 'has', 'had', 'having'],
    'do': ['do', 'does', 'did', 'done', 'doing'],
    'go': ['go', 'goes', 'went', 'gone', 'going'],
    'take': ['take', 'takes', 'took', 'taken', 'taking'],
    'strike': ['strike', 'strikes', 'struck', 'stricken', 'striking'],
    'stride': ['stride', 'strides', 'strode', 'stridden', 'striding'],
    'wear': ['wear', 'wears', 'wore', 'worn', 'wearing'],
    'get': ['get', 'gets', 'got', 'gotten', 'getting'],
    'keep': ['keep', 'keeps', 'kept', 'keeping'],
    'put': ['put', 'puts', 'putting'],
    'make': ['make', 'makes', 'made', 'making'],
    'show': ['show', 'shows', 'showed', 'shown', 'showing'],
    'give': ['give', 'gives', 'gave', 'given', 'giving'],
    'feel': ['feel', 'feels', 'felt', 'feeling'],
    'find': ['find', 'finds', 'found', 'finding'],
    'become': ['become', 'becomes', 'became', 'becoming'],
    'run': ['run', 'runs', 'ran', 'running'],
    'lead': ['lead', 'leads', 'led', 'leading'],
    'break': ['break', 'breaks', 'broke', 'broken', 'breaking'],
    'grow': ['grow', 'grows', 'grew', 'grown', 'growing'],
    'stand': ['stand', 'stands', 'stood', 'standing'],
    'hold': ['hold', 'holds', 'held', 'holding'],
    'bring': ['bring', 'brings', 'brought', 'bringing'],
    'think': ['think', 'thinks', 'thought', 'thinking'],
    'speak': ['speak', 'speaks', 'spoke', 'spoken', 'speaking'],
    'write': ['write', 'writes', 'wrote', 'written', 'writing'],
    'fall': ['fall', 'falls', 'fell', 'fallen', 'falling'],
    'set': ['set', 'sets', 'setting'],
    'see': ['see', 'sees', 'saw', 'seen', 'seeing'],
    'know': ['know', 'knows', 'knew', 'known', 'knowing'],
    'say': ['say', 'says', 'said', 'saying'],
    'tell': ['tell', 'tells', 'told', 'telling'],
    'come': ['come', 'comes', 'came', 'coming'],
    'leave': ['leave', 'leaves', 'left', 'leaving'],
    'lose': ['lose', 'loses', 'lost', 'losing'],
    'begin': ['begin', 'begins', 'began', 'begun', 'beginning'],
    'drive': ['drive', 'drives', 'drove', 'driven', 'driving'],
    'rise': ['rise', 'rises', 'rose', 'risen', 'rising'],
    'choose': ['choose', 'chooses', 'chose', 'chosen', 'choosing'],
    'draw': ['draw', 'draws', 'drew', 'drawn', 'drawing'],
    'eat': ['eat', 'eats', 'ate', 'eaten', 'eating'],
    'drink': ['drink', 'drinks', 'drank', 'drunk', 'drinking'],
    'build': ['build', 'builds', 'built', 'building'],
    'spend': ['spend', 'spends', 'spent', 'spending'],
    'send': ['send', 'sends', 'sent', 'sending'],
    'catch': ['catch', 'catches', 'caught', 'catching'],
    'teach': ['teach', 'teaches', 'taught', 'teaching'],
    'buy': ['buy', 'buys', 'bought', 'buying'],
    'fight': ['fight', 'fights', 'fought', 'fighting'],
    'seek': ['seek', 'seeks', 'sought', 'seeking'],
    'hear': ['hear', 'hears', 'heard', 'hearing'],
    'cut': ['cut', 'cuts', 'cutting'],
    'hit': ['hit', 'hits', 'hitting'],
    'spread': ['spread', 'spreads', 'spreading'],
    'tear': ['tear', 'tears', 'tore', 'torn', 'tearing'],
    'bear': ['bear', 'bears', 'bore', 'borne', 'born', 'bearing'],
    'fly': ['fly', 'flies', 'flew', 'flown', 'flying'],
    'lie': ['lie', 'lies', 'lay', 'lain', 'lying'],
    'lay': ['lay', 'lays', 'laid', 'laying'],
    'pay': ['pay', 'pays', 'paid', 'paying'],
    'sell': ['sell', 'sells', 'sold', 'selling'],
    'win': ['win', 'wins', 'won', 'winning'],
    'sit': ['sit', 'sits', 'sat', 'sitting'],
    'cry': ['cry', 'cries', 'cried', 'crying'],
    'rely': ['rely', 'relies', 'relied', 'relying'],
    'try': ['try', 'tries', 'tried', 'trying'],
    'apply': ['apply', 'applies', 'applied', 'applying'],
    'reply': ['reply', 'replies', 'replied', 'replying'],
    'deny': ['deny', 'denies', 'denied', 'denying'],
    'wag': ['wag', 'wags', 'wagged', 'wagging'],
    'stop': ['stop', 'stops', 'stopped', 'stopping'],
    'drop': ['drop', 'drops', 'dropped', 'dropping'],
    'plan': ['plan', 'plans', 'planned', 'planning'],
    'prefer': ['prefer', 'prefers', 'preferred', 'preferring'],
    'refer': ['refer', 'refers', 'referred', 'referring'],
    'occur': ['occur', 'occurs', 'occurred', 'occurring'],
    'permit': ['permit', 'permits', 'permitted', 'permitting'],
    'admit': ['admit', 'admits', 'admitted', 'admitting'],
    'necessity': ['necessity', 'necessities'],
    'expectation': ['expectation', 'expectations'],
    'measure': ['measure', 'measures', 'measured', 'measuring'],
    'organ': ['organ', 'organs'],
    'device': ['device', 'devices'],
    'resident': ['resident', 'residents'],
    'crime': ['crime', 'crimes'],
    'narrative': ['narrative', 'narratives'],
    'lip': ['lip', 'lips'],
    'row': ['row', 'rows'],
}

_VOCAB_TAG_RULES = [
    ('心理情绪', re.compile(
        r'\b(fear|urge|pity|delight|pride|proud|perturbed|bless|blessed|blessing|confess|intoxicate|quarrel|cry|savior|empathy)\b'
        r'|恐惧|冲动|怜悯|同情|骄傲|为傲|为乐|忐忑|不安|沉醉|陶醉|坦白|争吵|哭喊|幸事|荣幸|换位思考',
        re.IGNORECASE,
    )),
    ('动作神态', re.compile(
        r'\b(lick|wag|stride|whisper|shout|glare|stare|glance|nod|shrug|frown|sigh|tremble|gasp|sob|yell|scream|mutter|grin|blink|tiptoe)\b'
        r'|舔|摇尾巴|大步|嘴唇|皱眉|凝视|瞥|叹气|颤抖|低语|耳语|抽泣|尖叫|眨眼|踮脚',
        re.IGNORECASE,
    )),
    ('环保生态', re.compile(
        r'\b(heat island|ground shading|fir|climate|ecology|pollution|environment)\b'
        r'|热岛效应|地面遮荫|树荫|冷杉|环保|气候|生态|污染',
        re.IGNORECASE,
    )),
    ('科技生活', re.compile(
        r'\b(device|rechargeable|unplug|standby|laptop|tablet|install|uninstall|code|pre-set|reroute|rush hour|takeaway)\b'
        r'|电脑|平板|充电|待机|安装|卸载|编码|代码|预设|改变路线|高峰期|拥堵',
        re.IGNORECASE,
    )),
    ('文化艺术', re.compile(
        r'\b(aesthetics|ethnic|cross-ethnic|historical narratives|flute|drum|divination|time-honored|icon|fabric)\b'
        r'|美学|少数民族|民族|历史叙事|竹笛|长笛|鼓|占卜|历史悠久|偶像|肖像|织物|纤维',
        re.IGNORECASE,
    )),
    ('社会议题', re.compile(
        r'\b(urban|resident|violent crimes?|vulnerable|disadvantaged|charitable|fundraise|accountable|controversial|conservative|conventional|profit-driven|monetary|collaboration|collaborative|widespread|dealer)\b'
        r'|城市居民|暴力犯罪|弱势|条件差|慈善|集资|筹款|应负责任|有争议|保守|传统|利益驱动|货币|金钱|合作|普遍',
        re.IGNORECASE,
    )),
    ('医疗健康', re.compile(
        r'\b(internal organs?|constrict|pupil|aging)\b|内脏|瞳孔|收紧|老龄化',
        re.IGNORECASE,
    )),
    ('逻辑衔接', re.compile(
        r'\b(in the case of|in and of itself|as of right now|at least|at best|on a regular basis|related to|interpret|contradictory|consistent|agree with|conclude in|substitute|proportion|miss out on)\b'
        r'|就……而言|就其本身而言|截至目前|至少|充其量|定期地|与……相关|与……一致|以……结束|矛盾|一致|替代|比例|错失',
        re.IGNORECASE,
    )),
]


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

    # Disallow \ce{...} (both bare and inside MathJax) since mhchem often fails on AnkiDroid/Cloze
    if r'\ce{' in combined:
        errors.append(
            r"Found \ce{...} chemistry markup; convert to native HTML <sub>/<sup> and Unicode arrows (→, ⇌, ↑, ↓) for reliable rendering."
        )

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

    # Check unformatted plain-text chemical formulas / charges (e.g. H2O, CO2, S2O3^2-, Cr2O72-)
    plain_chem_probe = SUBJECT_PREFIX_RE.sub('', combined)
    plain_chem_probe = SOUND_TAG_RE.sub(' ', plain_chem_probe)
    plain_chem_probe = MATHJAX_DISPLAY_RE.sub(' ', MATHJAX_INLINE_RE.sub(' ', plain_chem_probe))
    plain_chem_probe = SUB_SUP_BLOCK_RE.sub(' ', plain_chem_probe)
    plain_chem_probe = HTML_TAG_RE.sub(' ', plain_chem_probe)
    plain_chem_probe = CLOZE_RE.sub(lambda m: f' {m.group(1)} ', plain_chem_probe)
    chem_hits = [
        tok for tok in (PLAIN_CHEM_FORMULA_RE.findall(plain_chem_probe) + PLAIN_CARET_CHARGE_RE.findall(plain_chem_probe))
        if tok not in NON_CHEM_TOKENS
    ]
    if chem_hits:
        preview = ', '.join(dict.fromkeys(chem_hits[:4]))
        errors.append(
            f"Found unformatted plain-text chemical formula(s)/charge(s) ({preview}); "
            "format subscripts/superscripts with HTML <sub>/<sup>."
        )

    return errors


def is_english_vocab_card(text: str, deck: str = '') -> bool:
    """Return True if a card belongs to Pattern 9 English vocabulary/phrases."""
    m = SUBJECT_PREFIX_RE.match(text or '')
    subject = m.group(1).strip() if m else ''
    module = (m.group(2) or '').strip() if m else ''
    if not subject and deck:
        parts = [p.strip() for p in deck.split('::') if p.strip()]
        subject = parts[1] if len(parts) >= 2 and parts[0] == '高考' else (parts[0] if parts else '')
    return subject == '英语' and any(k in module or k in (deck or '') for k in VOCAB_MODULE_KEYWORDS)


def _extract_vocab_head_term(text: str) -> str:
    """Extract the highlighted English target word/phrase from a Pattern 9 card."""
    m = SUBJECT_PREFIX_RE.match(text or '')
    body = text[m.end():] if m else (text or '')
    lead = re.split(r'<b>\s*【中文释义】|【中文释义】|<br\s*/?>', body, maxsplit=1, flags=re.IGNORECASE)[0]
    match = VOCAB_HIGHLIGHT_RE.search(lead)
    if match:
        raw = next((g for g in match.groups() if g is not None), '')
        return strip_html(CLOZE_RE.sub(lambda mm: mm.group(1), raw))
    return ''


def _vocab_word_regex(word: str) -> str:
    lw = word.lower()
    if lw in ('sb', 'sb.', 'sth', 'sth.'):
        return r"(?:\S+(?:\s+\S+){0,5}?)"
    if lw in ("one's", "sb's", "sth's", 'your', 'his', 'her', 'their', 'our', 'my'):
        return r"(?:my|your|his|her|its|our|their|one's|everyone's|someone's|[A-Za-z]+(?:'s|s'))"
    if lw == 'oneself':
        return r"(?:myself|yourself|himself|herself|itself|ourselves|themselves|oneself)"
    if lw == 'us':
        return r"(?:us|ourselves|me|myself|you|them|themselves)"
    if not re.match(r'^[A-Za-z][A-Za-z-]*$', word):
        return re.escape(word)
    if lw in _IRREGULAR_VOCAB_FORMS:
        return '(?:' + '|'.join(re.escape(f) for f in _IRREGULAR_VOCAB_FORMS[lw]) + ')'
    if '-' in word:
        return re.escape(word) + r'(?:s|es)?'
    if lw.endswith('e') and len(lw) > 3:
        stem = re.escape(word[:-1])
        return rf'(?:{re.escape(word)}(?:s|d|r)?|{stem}(?:ing|ed|es|d))'
    if lw.endswith('y') and len(lw) > 3 and lw[-2] not in 'aeiou':
        stem = re.escape(word[:-1])
        return rf'(?:{re.escape(word)}|{stem}(?:ies|ied|ying|ily|ier|iest))'
    return re.escape(word) + r'(?:s|es|ed|ing|er|est|d)?'


def _expand_vocab_candidates(term: str) -> List[str]:
    s = strip_html(term).replace('’', "'").replace('‘', "'").strip()
    s = re.sub(r'\s*\([^)]*\)', '', s).strip()
    if not s:
        return []
    if '↔' in s:
        return [p.strip() for p in s.split('↔') if p.strip()]
    if ' / ' in s:
        parts = [p.strip() for p in s.split('/') if p.strip()]
        if len(parts) >= 2:
            first_words = parts[0].split()
            last_words = parts[-1].split()
            if len(first_words) > 1 and all(len(p.split()) == 1 for p in parts[1:-1]):
                prefix = ' '.join(first_words[:-1])
                mid_first = first_words[-1]
                suffix = ' '.join(last_words[1:]) if len(last_words) > 1 else ''
                mid_last = last_words[0] if len(last_words) > 1 else parts[-1]
                out = [' '.join(x for x in (prefix, mid, suffix) if x) for mid in [mid_first] + parts[1:-1] + [mid_last]]
                out.extend(p for p in parts if p not in out)
                return out
        return sorted(parts, key=len, reverse=True)
    return [s]


def _compile_vocab_example_pattern(phrase: str) -> Optional[re.Pattern]:
    cleaned = phrase.replace('...', ' ... ').replace('…', ' ... ')
    raw_tokens = [t for t in cleaned.split() if t]
    if not raw_tokens:
        return None
    if len(raw_tokens) >= 3 and raw_tokens[-1].lower() == 'do' and raw_tokens[-2].lower() == 'to':
        raw_tokens = raw_tokens[:-1]
    while len(raw_tokens) > 1 and raw_tokens[0].lower() in ('sb', 'sb.', 'sth', 'sth.'):
        raw_tokens = raw_tokens[1:]
    while len(raw_tokens) > 1 and raw_tokens[-1].lower() in ('sb', 'sb.', 'sth', 'sth.'):
        raw_tokens = raw_tokens[:-1]

    gap_after = {
        'take', 'have', 'make', 'do', 'give', 'feel', 'show', 'warm', 'mix',
        'get', 'check', 'rely', 'be', 'offer', 'compare', 'the', 'a', 'an',
    }
    parts: List[str] = []
    for i, tok in enumerate(raw_tokens):
        if tok == '...':
            parts.append(r'(?:\s+\S+){0,5}?')
            continue
        frag = _vocab_word_regex(tok)
        if i > 0 and raw_tokens[i - 1] != '...':
            if raw_tokens[i - 1].lower() in gap_after:
                parts.append(r'(?:\s+[A-Za-z\'-]+){0,2}\s+' + frag)
            else:
                parts.append(r'\s+' + frag)
        elif i > 0:
            parts.append(r'\s+' + frag)
        else:
            parts.append(frag)
    return re.compile(r'\b' + ''.join(parts) + r'\b', re.IGNORECASE)


def highlight_vocab_in_example(text: str, deck: str = '') -> str:
    """Bold the target English word/phrase inside 【例句助记】 if not already bolded."""
    if not text or not is_english_vocab_card(text, deck):
        return text
    ex_match = EXAMPLE_SEGMENT_RE.search(text)
    if not ex_match:
        return text
    sentence = ex_match.group(2)
    if '<b>' in sentence.lower() or '<strong>' in sentence.lower():
        return text

    term = _extract_vocab_head_term(text)
    if not term:
        return text
    candidates = _expand_vocab_candidates(term)
    is_pair = '↔' in term
    out_sentence = sentence
    matched = False
    for cand in candidates:
        pat = _compile_vocab_example_pattern(cand)
        if pat is None or not pat.search(out_sentence):
            continue
        segments = re.split(r'(<b>.*?</b>)', out_sentence, flags=re.IGNORECASE | re.DOTALL)
        new_segs = []
        for seg in segments:
            if seg.lower().startswith('<b>'):
                new_segs.append(seg)
            else:
                new_segs.append(pat.sub(lambda mm: f'<b>{mm.group(0)}</b>', seg))
        out_sentence = ''.join(new_segs)
        matched = True
        if not is_pair:
            break

    if not matched:
        return text
    return f"{text[:ex_match.start(2)]}{out_sentence}{text[ex_match.end(2):]}"


def enrich_vocab_tags(tags: List[str], text: str, deck: str = '') -> List[str]:
    """Add scene/function tags for English vocab cards that only carry generic source tags."""
    cleaned = sanitize_tags(tags)
    if not is_english_vocab_card(text, deck):
        return cleaned

    has_specific = any(
        t not in GENERIC_VOCAB_TAGS and not re.fullmatch(r'20\d{6}', t)
        for t in cleaned
    )
    if has_specific:
        return cleaned

    term = _extract_vocab_head_term(text)
    m_meaning = MEANING_SEGMENT_RE.search(text or '')
    meaning = strip_html(CLOZE_RE.sub(lambda mm: mm.group(1), m_meaning.group(1))) if m_meaning else ''
    probe = f"{term} {meaning}".strip()

    added: List[str] = []
    term_words = [
        w for w in re.split(r'\s+', term.replace('/', ' '))
        if w and w.lower() not in ('sb', 'sth', 'sb.', 'sth.')
    ]
    if len(term_words) >= 2:
        added.append('高频短语')

    for tag, pattern in _VOCAB_TAG_RULES:
        if pattern.search(probe):
            added.append(tag)

    if any(t in added for t in ('动作神态', '心理情绪')):
        added.insert(0, '读后续写')

    out = list(cleaned)
    for t in added[:3]:
        if t not in out:
            out.append(t)
    if len(out) == len(cleaned):
        out.append('阅读高频')
    return out


def enrich_vocab_card(card: dict) -> dict:
    """Return a copy of a card dict with Pattern 9 example bolding and scene tags applied if missing."""
    updated = dict(card)
    deck = updated.get('deck', '')
    is_basic = str(updated.get('card_type', 'cloze')).strip().lower() == 'basic'
    if is_basic:
        front = updated.get('front', updated.get('text', ''))
        if is_english_vocab_card(front, deck):
            updated['tags'] = enrich_vocab_tags(updated.get('tags', []), front, deck)
        return updated

    text = updated.get('text', '')
    if is_english_vocab_card(text, deck):
        updated['text'] = highlight_vocab_in_example(text, deck)
        updated['tags'] = enrich_vocab_tags(updated.get('tags', []), updated['text'], deck)
    return updated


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
