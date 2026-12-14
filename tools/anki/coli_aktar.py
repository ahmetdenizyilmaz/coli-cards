#!/usr/bin/env python3
"""Convert supported AnkiWeb downloads for personal study. Python 3.11+, standard library only.

No network, account, Anki profile or cloud storage is used. Select .apkg files
downloaded from their respective publishers. The source archives are read only.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
from html import escape, unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import unicodedata
from urllib.parse import unquote
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, BadZipFile


@dataclass(frozen=True)
class Profile:
    slug: str
    title: str
    source: int
    deck_id: str
    count: int
    digest: str

    @property
    def url(self):
        return 'https://ankiweb.net/shared/info/' + str(self.source)


FIRST = Profile('YDS-YOKDIL-1-1000', 'YDS ve YÖKDİL · Kelimeler 1–1000',
                1490081224, 'anki-566c2a5cb89cfcc17fbd5665e32d3368', 1000,
                'faa1bc7bd3591970477366ec1127a6f76a29f484dd00fab78920d3c33d0babc0')
SECOND = Profile('YDS-YOKDIL-1001-2000', 'YDS ve YÖKDİL · Kelimeler 1001–2000',
                 1718428724, 'anki-5b2c0ac914e06436c78c1cb8e18fcd8a', 1000,
                 'd1d6b53f5509e95c0277488d252cdfc9e4a2cb1f3d4d1f0c272ad5637b1ac8b4')
SOCIAL = Profile('AYT-Sosyal', 'AYT Sosyal · Edebiyat, Tarih ve Coğrafya',
                 1086263185, 'anki-f5279270efad897dbcb48106bd3059a1', 1086,
                 'e6c7ccbe4863c0abb083abe8a63ba68b33f23b1767fed6e47b5f352906967405')
SCIENCE = Profile('YKS-Sayisal', 'YKS Sayısal · TYT ve AYT',
                  412262718, 'anki-ce3db3ec6907b23a6b9b8399069b419a', 2793,
                  '626affdf070c8ff6289ee640fd59f0539cc22d0591325c3eaff124cf7afe8ea1')
PROFILES = (FIRST, SECOND, SOCIAL, SCIENCE)
TITLES = {'01': 'Türkçe', '02': 'Tarih', '03': 'Coğrafya', '04': 'Felsefe',
          '05': 'Din Kültürü', '06': 'Matematik', '07': 'Geometri',
          '08': 'Fizik', '09': 'Kimya', '10': 'Biyoloji'}


CSS = """
.study {--ink:#17263a;--hint:#526174;--accent:#0e6758;--surface:#e9f5f1;--rule:#d7e3e8;--note:#3d579a;--glow:#e8effd;
box-sizing:border-box;width:100%;max-width:37em;margin:0 auto;text-align:left;font:1em/1.51 -apple-system,BlinkMacSystemFont,Roboto,'Segoe UI',Arial,sans-serif;
color:var(--ink);overflow-wrap:anywhere;word-wrap:break-word;}
.nightMode .study,.night_mode .study,.dark .study {--ink:#eef3fa;--hint:#b3bfd2;--accent:#98e1ca;--surface:#143731;--rule:#354355;--note:#b5cbff;--glow:#293853;}
.study .kicker{margin:0 0 .6em;color:var(--hint);font-size:.76em;font-weight:630;letter-spacing:.025em;}
.study .head {margin:.15em 0 .5em;font-size:1.56em;font-weight:715;letter-spacing:-.022em;line-height:1.22;}
.study .question {font-size:1.09em;font-weight:590;line-height:1.46;}
.study .body {font-size:1.025em;line-height:1.52;}
.study .body+.body {margin-top:.68em;}
.study .reply {border-radius:.8em;background:var(--surface);margin:.9em 0 .55em;padding:.76em .9em;}
.study .reply:first-child {margin-top:0}
.study .reply .body {font-size:1.13em;font-weight:640;line-height:1.4;}
.study .reply .body.long {font-size:1.02em;font-weight:500;}
.study .aside {margin:.88em 0;padding-top:.77em;border-top:1px solid var(--rule);font-size:.92em;color:var(--hint);}
.study .aside .caption{color:var(--note);}
.study .caption {font-weight:700;font-size:.79em;color:var(--accent);margin:0 0 .24em}
.study .context{font-size:1.02em;line-height:1.52;margin-top:.42em;}
.study .kw,.study .cloze {border-radius:.2em;font-weight:660;color:var(--note);background:var(--glow);padding:0 .08em;}
.study .cloze{color:var(--accent);background:var(--surface);}
.study .reply .cloze {background:transparent;}
.study sup,.study sub {font-size:.75em;line-height:0}
.study .dim {color:var(--hint);font-size:.92em;margin:0 0 .65em}
.study table {max-width:100%;border-collapse:collapse;}
.study td,.study th {overflow-wrap:anywhere;border:1px solid var(--rule);padding:.2em;}
.study img{display:block;max-width:100%;height:auto;margin:.5em auto;vertical-align:middle;border-radius:.32em;}
#io-wrapper {position:relative;width:100%;margin:0 auto;background:white;}
#io-original {position:relative;width:100%;z-index:1;}
#io-overlay {position:absolute;top:0;left:0;width:100%;z-index:2;}
#io-original img,#io-overlay img {display:block;width:100%;height:auto;max-height:none;margin:0;}
#io-header {font:600 .9em/1.45 -apple-system,sans-serif;overflow-wrap:anywhere;text-align:left;margin:0 0 .6em;}
@media(max-width:350px){.study .head{font-size:1.36em}.study .reply{padding:.7em;}}
"""


def short(text, n):
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


def tidy(text):
    return ' '.join(text.replace('\u200b', '').replace('\xad', '').replace('\ufeff', '').split())


def lines(text):
    # Retain word boundaries across Word <span> runs and merge formatting whitespace.
    text = re.sub(r'(?is)<!--.*?-->|<(script|style)\b.*?</\1>', '', text)
    text = re.sub(r'[\r\n]+', ' ', text)
    text = re.sub(r'(?i)<(?:br|/?div|/?p|/?li|/?tr)\b[^>]*>', '\n', text)
    text = unescape(re.sub(r'<[^>]*>', '', text))
    return [t for line in text.splitlines() if (t := tidy(line))]


def plain(markup):
    return tidy(' '.join(lines(markup)))


class SafeBody(HTMLParser):
    """Allow structural study markup and package-local images only."""
    permitted = {'b', 'strong', 'u', 'i', 'em', 'ul', 'ol', 'li', 'sup', 'sub',
                 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'span', 'div', 'p', 's'}

    def __init__(self, media):
        super().__init__(convert_charrefs=True)
        self.media = media
        self.used = set()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.permitted:
            self.parts.append('<' + tag + '>')
        if tag == 'br':
            self.parts.append('<br>')
        if tag == 'img':
            name = dict(attrs).get('src') or ''
            options = (name, unquote(name), unicodedata.normalize('NFC', unquote(name)))
            actual = next((k for k in options if k in self.media), None)
            if not actual:
                raise ValueError('Yerel görsel eksik: ' + name[:100])
            self.used.add(actual)
            self.parts.append('<img src="' + escape(actual) + '">')

    def handle_endtag(self, tag):
        if tag in self.permitted:
            self.parts.append('</' + tag + '>')

    def handle_data(self, data):
        self.parts.append(escape(data, quote=False))


def clean(text, media, used):
    node = SafeBody(media)
    node.feed(re.sub(r'(?is)<(script|style)\b.*?</\1>', '', text))
    node.close()
    used.update(node.used)
    out = ''.join(node.parts).strip()
    return re.sub(r'(?:\s*<br>\s*){3,}', '<br><br>', out).strip()


def block(label, content, css='reply'):
    stretch = ' long' if len(plain(content)) > 115 else ''
    return (f'<div class="{css}"><div class="caption">{escape(label)}</div>'
            f'<div class="body{stretch}">{content}</div></div>')


def wrapper(section, content):
    return ('<article class="study" lang="tr"><div class="kicker">' +
            escape(section) + '</div>' + content + '</article>')


def record(profile, cid, typ, ordinal, section, title, preview, front, back, parts, visual):
    blocks, groups = [], []
    for label, content in parts:
        if not content:
            continue
        groups.append({'role': 'plain', 'title': label, 'indices': [len(blocks)]})
        blocks.append({'type': 'paragraph', 'runs': [{'text': short(content, 19000)}]})
    if not blocks or front == back or not title or not preview:
        raise ValueError('Eksik yüz: ' + cid)
    card = {'id': cid, 'title': short(title, 200), 'summary': short(preview, 235),
            'anki': {'noteType': typ, 'styleID': 'coli', 'ordinal': ordinal,
                     'front': front, 'back': back},
            'category': section, 'blocks': blocks, 'answerSections': groups,
            'sources': [{'title': profile.title + ' · AnkiWeb', 'url': profile.url}]}
    if not visual:
        card['lockScreenSummary'] = short(preview, 188)
        card['largePanelSummary'] = short(preview + '\n' + parts[0][1], 520)
    return card


def discipline(name):
    groups = name.split('::')
    course = groups[2] if len(groups) > 2 else groups[-1]
    sub = TITLES.get(course[:2], 'Matematik' if 'Trigonometry' in name else 'Karma')
    if len(groups) > 3:
        tier = re.search('TYT|AYT', groups[3])
        if tier:
            sub = tier[0] + ' ' + sub
    return sub


def text_question(q, a, section, mode=None):
    subject = plain(q) or section + ' · Görsel soru'
    answer = plain(a) or 'Görsel yanıt'
    front = wrapper(section, f'<div class="question">{q}</div>')
    if mode == 'cloze':
        content = block('Yanıt', a)
    else:
        # The app may substitute the front. Keeping the markers stops a double prompt.
        reprise = '<!--glance-frontside:start--><div class="dim">' + q + '</div><!--glance-frontside:end-->'
        if '<img ' in a:
            content = reprise + '<div class="body">' + a + '</div>'
        else:
            content = reprise + block('Yanıt', a)
    return subject, subject, front, wrapper(section, content), [('Yanıt', answer)]


def mask(fields, section, media, used):
    base, qmask, amask = (clean(fields[i], media, used) for i in (2, 3, 9))
    if any(x.count('<img ') != 1 for x in (base, qmask, amask)) or qmask == amask:
        raise ValueError('Maske veya görsel eksik')
    label = plain(fields[1]) or section + ' · Görsel soru'
    def face(top):
        return ('<div id="io-header">' + escape(label) + '</div><div id="io-wrapper">'
                '<div id="io-overlay">' + top + '</div><div id="io-original">' + base + '</div></div>')
    # The optional Back Extra field belongs only on the revealed side.
    detail = clean(fields[7], media, used)
    if not (plain(detail) or '<img ' in detail):
        return label, label, face(qmask), face(amask), [('Görsel', label)]
    answer = face(amask) + wrapper(section, block('Açıklama', detail, 'aside'))
    return label, label, face(qmask), answer, [('Açıklama', plain(detail) or label)]


def exam(fields, typ, ordinal, section, media, used):
    if typ == 'Image Occlusion Enhanced':
        return mask(fields, section, media, used)
    if typ.startswith('Cloze'):
        rx = re.compile(r'\{\{c1::(.*?)\}\}', re.S)
        if not rx.search(fields[0]):
            raise ValueError('Beklenen boşluk bulunamadı')
        # Protect inserted cloze labels while sanitising the surrounding markup.
        pieces = rx.split(fields[0])
        q, a = '', ''
        for i, piece in enumerate(pieces):
            if i % 2:
                answer, _, hint = piece.partition('::')
                q += '<span class="cloze">[' + escape(plain(hint) or '…') + ']</span>'
                a += '<span class="cloze">' + clean(answer, media, used) + '</span>'
            else:
                segment = clean(piece, media, used)
                raw = unescape(piece)
                if i and raw[:1].isspace():
                    segment = ' ' + segment
                if raw[-1:].isspace():
                    segment += ' '
                q += segment
                a += segment
        if len(fields) > 1 and fields[1].strip():
            a += '<br>' + clean(fields[1], media, used)
        return text_question(q, a, section, 'cloze')
    q, a = (clean(fields[i], media, used) for i in (ordinal, 1-ordinal))
    if not (plain(q) or '<img ' in q) or not (plain(a) or '<img ' in a):
        raise ValueError('Soru veya yanıt boş')
    return text_question(q, a, section)


TR = re.compile(r'[ğışçöüĞİŞÇÖÜ]')
LABEL = re.compile(
    r'\s+(?:fiil|isim|sıfat|phrasal|zarf|bağlaç|edat|sayıl\w*|geçişli|'
    r'geçişsiz|deyim|ünlem|atasözü|birleşik|argo|çoğulu|kelimesi\w*|yapısı|kalıbı|'
    r'tarih tabiri|noun|verb|idiom|adjective|adverb|preposition)\b', re.I)
PHONETIC = re.compile(r'\s*\((?!it\)|from\)|be\)|to\)|s\)|being\)|one.s\))[^()]{0,48}\)')
DIVIDE = re.compile(r'\s*(?:=|:\s+)\s*')
LABELLED = re.compile(
    r'^\s*(eş\s*anlamlı\w*|yakın\s*anlamlı\w*|zıt\s*anlamlı\w*|karşıt\s*anlamlı\w*|'
    r'synonyms?|antonyms?)\s*[:=–-]?\s*', re.I)


def unique(texts):
    return list(dict.fromkeys(s for s in texts if s))


def unclutter(s):
    s = re.sub(r'^(\d+)[.)-]\s*(?=\w)', r'\1. ', s)
    s = re.sub(r',(?=[^\W\d_])', ', ', s)
    return tidy(s)


def head(s):
    s = LABEL.split(PHONETIC.sub('', s))[0].strip(' ,;')
    return DIVIDE.split(s, 1)[0].strip().rstrip(':')


def english(s):
    return len(s) > 1 and bool(re.search('[a-zA-Z]', s)) and not (
        TR.search(s) or re.search(r'[=Ææ@]|\b(kelime|isim|bir|veya|verir|fiil|olarak|demek)\b', s, re.I))


def recover(f):
    """Break a single-sided note at its own language or outline boundaries."""
    first, *rest = f
    word = head(first)
    pair = DIVIDE.split(PHONETIC.sub('', first), 1)
    if len(pair) == 2 and pair[0] and pair[1]:
        rhs = DIVIDE.split(pair[1])[-1].strip()
        return [word or pair[0]], [rhs] + rest
    if not rest or (word and english(word) and all(english(e) and len(e.split()) > 2 for e in rest)):
        # A whole sentence with no gloss is still suitable for a one-word recall.
        s = max(rest or [first], key=len)
        terms = re.findall(r"\b[A-Za-z]+(?:['’-][A-Za-z]+)?\b", s)
        term = word if word and s != first and word.lower() in s.lower() else max(terms, key=len)
        gap = re.sub(re.escape(term), '[…]', s, flags=re.I, count=1)
        return [gap], [term, s] + [t for t in rest if t != s]
    if not word or not english(word) or first.isupper() or TR.search(first) and len(first) > 54:
        candidates = [t for t in rest if english(t) and len(t.split()) >= 3]
        if candidates:
            return [candidates[0]], [t for t in rest if t != candidates[0]]
        if word and english(word):
            return [word], rest
        if not word:
            return recover(rest)
    if not word or TR.search(word):
        return [first.split()[0].strip('“"') + ' …'], [first] + rest
    if len(rest) > 1 and any(TR.search(x) for x in rest):
        definition = next((s for s in rest if TR.search(s) and not english(s)
                          and not s.lower().startswith(('bu ', 'kavram ', 'aynı ', 'telaffuz ', 'sesdeş ', 'birinci '))
                          and (len(s.split()) >= 4 or s == rest[-1])), None)
        if definition:
            rest = [definition] + [s for s in rest if s != definition]
    return [word], rest


def split_vocab(fields):
    f, b = map(lines, fields[:2])
    if not f:
        raise ValueError('Soru alanı bulunamadı')
    if not b:
        f, b = recover(f)
    word, more = head(f[0]), f[1:]
    if not word and more:
        word, more = head(more[0]), more[1:]
    if TR.search(word):
        if any(english(t) for t in more):
            word = next(t for t in more if english(t))
        elif len(b) == 1 and english(b[0]):
            return b[0], [], [('Türkçe karşılığı', [f[0]])]
        else:
            word = re.split(r'[\s,]+', word, 1)[0].strip('“"')
    if not word:
        raise ValueError('Başlık bulunamadı')
    prompt, rest = [], []
    for t in unique(more):
        if t == word:
            continue
        if english(t):
            prompt.append(re.sub(r'^\d+[.)]\s*(?=\w)', '', t))
        else:
            rest.append(t)
    meanings, notes, synonyms, antonyms = [], [], [], []
    for t in unique(b):
        tag = LABELLED.match(t)
        if tag:
            sub = antonyms if tag[1].lower().startswith(('zıt', 'karşıt', 'antonym')) else synonyms
            sub.append(t[tag.end():].strip())
        elif meanings and not re.match(r'^\d+[.)-]', t):
            notes.append(t)
        else:
            meanings.append(t)
    if not meanings:
        meanings, notes = b[:1], b[1:]
    groups = [('Karşılığı' if '[…]' not in word else 'Eksik sözcük', meanings),
              ('Eş ve yakın anlamlılar', synonyms), ('Karşıt anlamlılar', antonyms),
              ('Kullanım notu', notes + rest)]
    return word, prompt, groups


def emphasize(s, word):
    token = re.sub(r'^to\s+|\s+(?:something|somebody|someone)$', '', word, flags=re.I)
    if len(token) < 2 or len(token) > 65:
        return escape(s, quote=False)
    match = re.search(r'(?<![a-z])' + re.escape(token) + r'(?:s|es|d|ed|ing)?(?![a-z])', s, re.I)
    if not match:
        return escape(s, quote=False)
    return (escape(s[:match.start()], quote=False) + '<span class="kw">' +
            escape(match[0], quote=False) + '</span>' + escape(s[match.end():], quote=False))


def vocab(section, entry):
    word, examples, parts = entry
    word = tidy(word)
    terms = unique(unclutter(t) for t in examples if t and t.strip().lower() != word.lower())
    main = next((s for s in terms if len(s.split()) >= 4 and re.search(r'[.!?]$', s)),
                terms[0] if terms else None)
    extra = [t for t in terms if t != main]
    face = 'head' if len(word) <= 49 else 'question'
    lead = f'<div class="{face}" lang="en">{escape(word, quote=False)}</div>'
    if main:
        lead += '<div class="context" lang="en">' + emphasize(main, word) + '</div>'
    markup, groups = [], []
    for cap, values in list(parts) + [('Diğer örnekler', extra)]:
        rows = unique(unclutter(v) for v in values if v)
        if not rows:
            continue
        groups.append((cap, '\n'.join(rows)))
        html = '<br>'.join(escape(v, quote=False) for v in rows)
        markup.append(block(cap, html, 'aside' if markup else 'reply'))
    if not markup:
        raise ValueError('Yanıt anahtarı eksik')
    preview = word + ('\n' + main if main else '')
    return word, preview, wrapper(section, lead), wrapper(section, lead + ''.join(markup)), groups


def source_rows(archive, profile):
    table = 'collection.anki21' if 'collection.anki21' in archive.namelist() else 'collection.anki2'
    db = sqlite3.connect(':memory:')
    try:
        if not hasattr(db, 'deserialize'):
            raise ValueError('SQLite deserialize desteği olan Python 3.11 veya üstü gerekli.')
        db.deserialize(archive.read(table))
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        m, d = db.execute('select models,decks from col').fetchone()
        models, names = json.loads(m), json.loads(d)
        order = {nid: index for index, (nid,) in enumerate(db.execute('select id from notes order by id'))}
        rows = []
        for nid, guid, mid, data, did, ordinal in db.execute(
            'select n.id,n.guid,n.mid,n.flds,c.did,c.ord from cards c join notes n on n.id=c.nid order by c.id'
        ):
            cid = 'anki-' + sha256(f'{guid}:{mid}:{ordinal}'.encode()).hexdigest()[:32]
            rows.append((order[nid], cid, models[str(mid)]['name'], ordinal, names[str(did)]['name'], data.split('\x1f')))
        if len(rows) != profile.count or len(set(row[1] for row in rows)) != len(rows):
            raise ValueError('Kaynak kart sayısı veya kimlikleri değişmiş.')
        return rows
    finally:
        db.close()


# Zero-based positions in the exact, SHA-256-pinned collections sorted by note ID.
# Avoid confusing a known ambiguous source answer with a validated answer key.
REVIEW = {
    FIRST: {50, 58, 73, 112, 210, 265, 276, 499, 519, 589, 679, 687, 742, 770, 808, 914},
    SECOND: {147, 202, 235, 236, 237, 434, 457, 519, 685, 755, 789, 929, 961, 971},
    SOCIAL: {8, 73, 134, 153, 158, 360, 399, 402, 429, 431, 444, 478, 736, 799, 860, 869, 1084},
    SCIENCE: {29, 80, 83, 84, 996, 997, 998, 999, 1000, 1001, 1442, 1443,
              1654, 1656, 2355, 2356, 2359, 2360, 2361, 2362, 2368},
}


def convert(archive, profile, include_unchecked=False):
    entries = source_rows(archive, profile)
    media = {v: k for k, v in json.loads(archive.read('media')).items()}
    used = set()
    cards, seen, joined, flagged = [], {}, {}, []
    for index, cid, typ, ordinal, deck, fields in entries:
        if not include_unchecked and (index in REVIEW[profile] or
                (profile in (FIRST, SECOND) and not lines(fields[1]))):
            flagged.append(cid)
            continue
        if profile in (FIRST, SECOND):
            section = 'YDS · YÖKDİL'
            entry = split_vocab(fields)
            rendered = vocab(section, entry)
        else:
            section = 'AYT Sosyal' if profile == SOCIAL else discipline(deck)
            rendered = exam(fields, typ, ordinal, section, media, used)
        title, preview, front, back, parts = rendered
        if not title or not parts or not parts[0][1] or front == back:
            raise ValueError('Eksik veya yinelenen kart yüzü: ' + cid)
        # Only identical views are duplicates. Reverse, cloze and image variants stay separate.
        key = (front, back)
        if key in seen:
            joined[cid] = seen[key]
            continue
        seen[key] = cid
        cards.append(record(profile, cid, typ, ordinal, section, title, preview,
                            front, back, parts, '<img ' in (front + back)))
    if len(cards) + len(joined) + len(flagged) != len(entries):
        raise ValueError('Dönüşüm sonrasında kart sayısı uyuşmuyor.')
    paths, files = {}, {}
    for name in sorted(used):
        ext = Path(name).suffix.lower()
        if ext not in ('.jpg', '.png', '.jpeg', '.gif', '.webp', '.svg'):
            raise ValueError('Görsel biçimi tanınmadı: ' + ext)
        content = archive.read(media[name])
        if not content:
            raise ValueError('Görsel boş: ' + name)
        path = 'media/' + sha256(content).hexdigest()[:32] + ext
        paths[name] = path
        files[path] = content
    deck = {'schemaVersion': 1, 'id': profile.deck_id, 'title': profile.title, 'revision': 2,
            'cards': cards, 'ankiStyles': {'coli': CSS}, 'ankiMedia': paths}
    files['deck.json'] = json.dumps(deck, ensure_ascii=False, separators=(',', ':')).encode()
    return files, joined, flagged


def write_pack(files, path, replace=False):
    if not replace and path.exists():
        raise FileExistsError('Dosya zaten var: ' + str(path) + ' (yenilemek için --replace)')
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        new = Path(temp) / 'package'
        with ZipFile(new, 'w') as archive:
            for name in sorted(files):
                entry = ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, files[name], compress_type=ZIP_DEFLATED, compresslevel=6)
        with ZipFile(new) as archive:
            if archive.testzip() or set(archive.namelist()) != set(files):
                raise ValueError('Paket bütünlüğü doğrulanamadı.')
        if replace:
            os.replace(new, path)
        else:
            # An exclusive link also protects a file created during conversion.
            try:
                os.link(new, path)
            except FileExistsError:
                raise
            except OSError:
                import shutil
                with new.open('rb') as origin, path.open('xb') as target:
                    shutil.copyfileobj(origin, target)


def build(source, output=None, replace=False, include_unchecked=False):
    source = Path(source)
    if source.suffix.lower() != '.apkg':
        raise ValueError('Lütfen bir .apkg dosyası seçin.')
    with source.open('rb') as stream:
        digest = sha256()
        while part := stream.read(1024 * 1024):
            digest.update(part)
        profile = next((p for p in PROFILES if p.digest == digest.hexdigest()), None)
        if not profile:
            raise ValueError('Bu dosya desteklenen dört sürümle eşleşmiyor. Listeyi görmek için --list kullanın.')
        stream.seek(0)
        with ZipFile(stream) as archive:
            files, joined, flagged = convert(archive, profile, include_unchecked)
    parent = Path(output) if output else source.parent / 'Coli'
    path = parent / (profile.slug + '.flashpack')
    write_pack(files, path, replace)
    return (f'{path} · {profile.count - len(joined) - len(flagged)} kart · '
            f'{len(joined)} tekrar birleştirildi · {len(flagged)} kart yalnızca kaynakta kaldı')


def main(argv=None):
    parser = argparse.ArgumentParser(description='YKS ve YDS dosyalarını çevrimdışı olarak Coli paketine dönüştürür.')
    parser.add_argument('files', metavar='DOSYA', nargs='*', type=Path, help='Yerel .apkg dosyaları')
    parser.add_argument('-o', '--output', type=Path, help='Hedef klasör (varsayılan: kaynak konumundaki Coli klasörü)')
    parser.add_argument('--list', action='store_true', help='Desteklenen dört AnkiWeb sürümünü göster')
    parser.add_argument('--replace', action='store_true', help='Aynı adlı çıktı dosyalarını yenile')
    parser.add_argument('--include-unchecked', action='store_true',
                        help='Yanıtı boş veya kontrol gerektiren kaynak notlarını da otomatik dönüştür')
    args = parser.parse_args(argv)
    if args.list:
        for p in PROFILES:
            print(f'{p.title} · {p.count} kart\n{p.url}\nSHA-256 {p.digest}\n')
        return 0
    gui = not args.files
    if gui:
        try:
            import tkinter as tk
            from tkinter import filedialog, messagebox
            root = tk.Tk()
            root.withdraw()
        except Exception:
            parser.error('Dosya seçim penceresi açılamadı. .apkg dosya yollarını komuta ekleyin.')
        args.files = [Path(p) for p in filedialog.askopenfilenames(
            title='İndirdiğiniz desteleri seçin', filetypes=[('Anki paketi', '*.apkg')])]
    failed, report = False, []
    for source in args.files:
        try:
            report.append(build(source, args.output, args.replace, args.include_unchecked))
        except (OSError, ValueError, sqlite3.Error, KeyError, BadZipFile) as exc:
            failed = True
            report.append(f'{source.name} · {exc}')
    if report:
        msg = '\n\n'.join(report)
        if gui:
            (messagebox.showwarning if failed else messagebox.showinfo)('Coli', msg)
        elif sys.stdout:
            print(msg)
    if gui:
        root.destroy()
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
