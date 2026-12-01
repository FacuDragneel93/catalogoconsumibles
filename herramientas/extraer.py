"""Genera data.js e img/*.webp del catálogo online de consumibles GTC a partir del PDF del catálogo impreso.

Uso (desde la carpeta del proyecto):
    python herramientas/extraer.py "ruta/al/Catálogo de consumibles 2026.pdf"
Opcional: --sin-fotos para regenerar solo data.js.
"""
import json, re, sys, os, unicodedata
import pymupdf as fitz
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = re.compile(r'^[0-9A-Z][0-9A-Za-z\-/\.]{3,}$')
HDR = {'Código', 'Compatibilidades', 'Capacidad', 'Color', 'Cant. x Caja', 'Rendimiento', 'en Copias', 'Material',
       'Medida', 'Descripción', 'Cantidad por caja', 'Tipo', 'Formato', 'Cant. de Hojas', 'Gramaje', 'Cant. de', 'Hojas'}


def events(doc):
    """Lee cada página y devuelve una lista ordenada de títulos, encabezados de tabla, grupos (marcas) y filas."""
    ev = []
    for pn, p in enumerate(doc, 1):
        L = []
        for b in p.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                t = ''.join(s['text'] for s in l['spans']).replace('\xa0', ' ')
                t = re.sub(r'\s+', ' ', t).strip()
                if not t:
                    continue
                x0, y0, x1, y1 = l['bbox']
                sp = max(l['spans'], key=lambda s: len(s['text'].strip()))
                L.append(dict(t=t, x0=x0, xc=(x0 + x1) / 2, y=(y0 + y1) / 2, sz=sp['size'], f=sp['font']))
        L.sort(key=lambda a: (round(a['y']), a['x0']))
        used = set()
        for i, a in enumerate(L):
            if a['sz'] >= 12 and 'Black' in a['f']:
                ev.append(dict(p=pn, y=a['y'], k='title', sz=a['sz'], t=a['t'])); used.add(i)
        tables = []
        for i, a in enumerate(L):
            if a['t'] in HDR and 'Bold' in a['f']:
                used.add(i)
                for tb in tables:
                    if abs(tb['y'] - a['y']) < 12:
                        tb['cols'].append(a); break
                else:
                    tables.append(dict(y=a['y'], cols=[a]))
        for tb in tables:
            merged = []
            for c in sorted(tb['cols'], key=lambda c: c['xc']):
                if merged and abs(merged[-1]['xc'] - c['xc']) < 25:
                    merged[-1] = dict(merged[-1], t=merged[-1]['t'] + ' ' + c['t'])
                else:
                    merged.append(dict(c))
            names = [c['t'] for c in merged]
            if names[0] != 'Código':
                names, merged = ['Código'] + names, [dict(xc=70)] + merged
            tb['names'], tb['xcs'] = names, [c['xc'] for c in merged]
            ev.append(dict(p=pn, y=tb['y'], k='header', cols=names))
        tables.sort(key=lambda t: t['y'])

        def table_for(y):
            cur = None
            for tb in tables:
                if tb['y'] < y:
                    cur = tb
            return cur
        rows = {}
        for i, a in enumerate(L):
            if i not in used and CODE.match(a['t']) and a['x0'] < 100:
                used.add(i); rows[i] = dict(code=a['t'], y=a['y'], cells={})
        for i, a in enumerate(L):
            if i in used:
                continue
            tb = table_for(a['y'])
            if not tb:
                continue
            cand = [(abs(r['y'] - a['y']), j) for j, r in rows.items() if table_for(r['y']) is tb]
            if cand:
                dist, j = min(cand)
                if dist < 6.5:
                    ci = min(range(1, len(tb['xcs'])), key=lambda k: abs(tb['xcs'][k] - a['xc']))
                    c = rows[j]['cells']; c[ci] = (c.get(ci, '') + ' ' + a['t']).strip(); used.add(i); continue
            if 'Bold' in a['f'] and a['t'].isupper() and a['sz'] < 12:
                ev.append(dict(p=pn, y=a['y'], k='group', t=a['t'])); used.add(i)
        for r in rows.values():
            tb = table_for(r['y'])
            ev.append(dict(p=pn, y=r['y'], k='row', v=[r['code']] + [r['cells'].get(k, '') for k in range(1, len(tb['xcs']))]))
    ev.sort(key=lambda e: (e['p'], e['y']))
    return ev


def strip_acc(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


BRANDS = ['Brother', 'Epson', 'Canon', 'Samsung', 'Lexmark', 'Xerox', 'Ricoh', 'Kyocera', 'Pantum', 'Okidata', 'Minolta', 'Konica',
          'Sharp', 'Toshiba', 'Oce', 'Riso', 'Duplo', 'Cifra', 'Casio', 'Citizen', 'Olivetti', 'Star', 'Bematech', 'IBM', 'Nixdorf']


def clean(s):
    s = s.replace('ﬁ', 'fi').replace('ﬂ', 'fl')
    s = re.sub(r'\bPara\s*/\s*', 'Para ', s)
    s = re.sub(r'\bpara\s*/\s*', 'Para ', s)
    s = re.sub(r'\bP/\s*', 'Para ', s)
    s = re.sub(r'\b(' + '|'.join(BRANDS) + r'|HP)(?=[A-Z0-9])', r'\1 ', s)
    s = re.sub(r'\s*/\s*$', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def brand_of(text, group):
    t = strip_acc(text).lower()
    out = []
    if group:
        g = group.split()[0].capitalize()
        out.append('HP' if g == 'Hp' else g)
    for b in BRANDS + ['HP']:
        if re.search(r'\b' + b.lower() + r'\b', t) and b not in out:
            out.append(b)
    if re.search(r'\bn\.?c\.?r\b', t):
        out.append('NCR')
    if 'Konica' in out and 'Minolta' not in out:
        out.append('Minolta')
    if 'Konica' in out:
        out.remove('Konica')
    if re.search(r'\bbizhub\b', t) and 'Minolta' not in out:
        out.append('Minolta')
    return out


COLNAMES = {'Código': 'Código', 'Compatibilidades': 'Compatibilidad', 'Compatibilidades Compatibilidades': 'Compatibilidad',
            'Capacidad': 'Capacidad', 'Color': 'Color', 'Cant. x Caja': 'Caja', 'Cantidad por caja': 'Caja',
            'Rendimiento en Copias': 'Rendimiento', 'en Copias Rendimiento': 'Rendimiento', 'Material': 'Material', 'Medida': 'Medida', 'Descripción': 'Descripción',
            'Tipo': 'Tipo', 'Formato': 'Formato', 'Cant. de Hojas': 'Hojas', 'Gramaje': 'Gramaje'}

SUBS = {'CINTAS MATRICIALES': 'Cintas matriciales', 'CINTAS ROTULADORAS BROTHER': 'Cintas rotuladoras Brother',
        'ENTINTADORES': 'Entintadores', 'CUCHILLAS / FILMS / FUSER BELT': 'Cuchillas, films y fuser belt',
        'CILINDROS / UNIDAD DE IMAGEN / KIT DE ENGRANAJES': 'Cilindros, unidades de imagen y kits de engranajes',
        'RODILLOS FUSOR, PRESION Y CARGA': 'Rodillos fusor, presión y carga', 'TONER ALTERNATIVO': 'Tóner alternativo GTC · Integral',
        'KITS DE MANTENIMIENTO': 'Kits de mantenimiento', 'MASTERS': 'Masters', 'TINTAS DUPLICADORAS': 'Tintas duplicadoras'}

SECTIONS = [
    dict(id='tintas', n='Tintas inkjet', d='Cartuchos compatibles para Brother, Epson y HP, incluidos los de gran formato.'),
    dict(id='continuo', n='Tintas para sistema continuo', d='Botellas de tinta para impresoras con tanque (EcoTank, InkTank y sistemas continuos).'),
    dict(id='papeles', n='Papeles especiales', d='Papel fotográfico, autoadhesivo y para sublimar en A4.'),
    dict(id='toners', n='Tóners y unidades de imagen', d='Rendimiento calculado al 5 % de cobertura de una hoja A4.'),
    dict(id='cintas', n='Cintas', d='Cintas matriciales, rotuladoras Brother y entintadores.'),
    dict(id='copiadoras', n='Insumos para fotocopiadoras', d='Repuestos y consumibles para equipos de oficina y producción.'),
]


def build(ev):
    secs = {s['id']: dict(s, blocks=[]) for s in SECTIONS}
    sec = sub = None
    cols = None
    group = None
    block = None
    for e in ev:
        k = e['k']
        if k == 'title':
            T = strip_acc(e['t']).upper()
            if e['sz'] > 17:
                if T.startswith('MAS SOLUCIONES') or T.startswith('PARA TU NEGOCIO'):
                    sec = None
                elif 'CONTINUO' in T or T == 'TINTAS INKJET PARA':
                    sec = 'continuo'
                elif T.startswith('TINTAS INKJET'):
                    sec = sec if sec == 'continuo' and e['p'] == 4 and e['y'] > 200 else 'tintas'
                elif T.startswith('TONERS') or T == 'DE IMAGEN':
                    if sec != 'toners':
                        group = None
                    sec = 'toners'
                elif T == 'CINTAS':
                    sec = 'cintas'
                elif T.startswith('INSUMOS PARA') or T == 'FOTOCOPIADORAS':
                    sec = 'copiadoras'
            else:
                sub = SUBS.get(T, e['t'].capitalize())
                group = None
        elif k == 'header':
            if len(e['cols']) < 3:
                continue
            cols = [COLNAMES.get(c, c) for c in e['cols']]
            if 'Tipo' in cols:
                sec, sub, group = 'papeles', None, None
            if sec in ('tintas', 'continuo', 'papeles', 'toners'):
                sub = None
            # Pantum table at the bottom of p.9 has its brand as a logo, not as text
            if e['p'] == 9 and e['y'] > 500:
                group = 'PANTUM'
        elif k == 'group':
            if e['t'] == 'PAPELES ESPECIALES':
                continue
            group = e['t']
        elif k == 'row' and sec:
            S = secs[sec]
            key = (sub, tuple(cols))
            block = next((b for b in S['blocks'] if b['key'] == key), None)
            if not block:
                block = dict(key=key, t=sub, cols=cols, rows=[]); S['blocks'].append(block)
            v = [clean(x) for x in e['v']]
            v[0] = e['v'][0]
            g = group.title().replace('Hp', 'HP') if group else ''
            g = g.replace('Para Grandes Formatos', '· gran formato')
            text = ' '.join(v[1:])
            block['rows'].append(dict(g=g, v=v, b=brand_of(text, group if sec not in ('copiadoras', 'cintas') else '')))
    out = []
    for s in SECTIONS:
        S = secs[s['id']]
        bl = []
        for b in S['blocks']:
            bl.append(dict(t=b['t'], c=b['cols'], r=[[r['g'], r['b']] + r['v'] for r in b['rows']]))
        out.append(dict(id=s['id'], n=s['n'], d=s['d'], b=bl))
    return out


# Fotos: xref del PDF → archivo. Las que tienen máscara se exportan con transparencia.
PHOTOS = {
    'tigre': (26, 900), 'tintas': (38, 1200), 'cart-c': (39, 360), 'cart-m': (40, 360), 'cart-a': (41, 360), 'cart-n': (42, 360),
    'continuo': (44, 1400), 'botella-c': (45, 260), 'botella-m': (46, 260), 'botella-a': (47, 260), 'botella-n': (48, 260),
    'toners': (49, 1200), 'caja-toner': (50, 520), 'pantum': (52, 1400), 'cintas': (57, 1200), 'caja-cinta': (58, 360),
    'copiadoras': (63, 1200),
}


def photos(doc):
    os.makedirs(os.path.join(ROOT, 'img'), exist_ok=True)
    for name, (x, w) in PHOTOS.items():
        pix = fitz.Pixmap(doc, x)
        if pix.colorspace and pix.colorspace.n == 4:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        sm = doc.xref_get_key(x, 'SMask')[1]
        if sm not in ('null', ''):
            pix = fitz.Pixmap(pix, fitz.Pixmap(doc, int(sm.split()[0])))
        mode = 'RGBA' if pix.alpha else 'RGB'
        im = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
        if mode == 'RGBA':
            bb = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
            if bb:
                im = im.crop(bb)
        if im.width > w:
            im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        im.save(os.path.join(ROOT, 'img', name + '.webp'), 'WEBP', quality=80, method=6)
        print('img', name, im.size)


if __name__ == '__main__':
    pdf = sys.argv[1]
    doc = fitz.open(pdf)
    data = build(events(doc))
    n = sum(len(b['r']) for s in data for b in s['b'])
    with open(os.path.join(ROOT, 'data.js'), 'w', encoding='utf-8') as f:
        f.write('/* Generado por herramientas/extraer.py desde "' + os.path.basename(pdf) + '". No editar a mano: corregir el PDF y regenerar.\n'
                '   Sección → bloques {t: subtítulo, c: columnas, r: filas [grupo, [marcas], …valores de c]}. */\n')
        f.write('window.GC=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('],[', '],\n[') + ';\n')
    print('data.js', n, 'códigos')
    for s in data:
        print(' ', s['id'], [(b['t'], len(b['r'])) for b in s['b']])
    if '--sin-fotos' not in sys.argv:
        photos(doc)
