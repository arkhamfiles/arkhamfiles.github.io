#!/usr/bin/env python3
"""허브 chapters.html 챕터 1 ‘규칙 보충 해설’(notes), ‘FAQ’(faq) 탭 ↔ json/hub_c1_<탭>.json

  python3 hub_c1_tabs.py extract   chapters.html의 두 탭 본문을 항목별 json으로 옮김(처음 한 번)
  python3 hub_c1_tabs.py build     json(+ 룰링 편집기 저장분)으로 두 탭 본문과 목차를 다시 만듦
                                   (챕터 2 FAQ 탭도 편집기에서 고친 본문으로, apply_c2)

json 구조: {"tab": "notes", "parts": [문자열 또는 마디]}
  마디: {"h2": 제목 HTML, "id": …} 단원 제목
        {"id"(없을 수 있음), "cls": 판 표시, 확장 기호 클래스(예: "V1_1 tdl"), "title": 제목 HTML(없을 수 있음),
         "body": 본문 HTML} 항목, 또는 본문 대신 "parts": [문자열 또는 마디](하위 항목을 품은 묶음)
문자열은 마디 사이의 공백, 묶음 머리글 등 원문 그대로. extract 직후 build 결과는 지금 본문과 글자 하나까지 같음.
"""
import re, sys, json, os, html
HERE = os.path.dirname(os.path.abspath(__file__))
HUB = os.path.join(HERE, 'chapters.html')
TABS = ['notes', 'faq']
CONTENT = '<div class="content-panel grimoire-list nativecontent" data-sub="{}" data-ch="c1">'
TOC = '<div class="toc-panel toc nativetoc" data-sub="{}" data-ch="c1">'
ART = re.compile(r'<article class="rules-block((?: [^"]*)?)"( id="([^"]+)")?>(?:<h3 class="block-title">(.*?)</h3>)?<div class="block-body">(.*)</div></article>\Z', re.S)
H2 = re.compile(r'<h2 class="subsec-title" id="([^"]+)">(.*)</h2>\Z', re.S)

def span(doc, tag):
    a = doc.index(tag) + len(tag); d = 1
    for m in re.finditer(r'<div\b|</div>', doc[a:]):
        d += 1 if m.group(0) == '<div' else -1
        if d == 0: return a, a + m.start()
    raise ValueError(tag)

def split(seg):
    out, i = [], 0
    while i < len(seg):
        m = re.compile(r'<(article|h2)\b').search(seg, i)
        if not m: out.extend(strseg(seg[i:])); break
        if m.start() > i: out.extend(strseg(seg[i:m.start()]))
        if m.group(1) == 'h2':
            e = seg.index('</h2>', m.start()) + 5; mm = H2.match(seg[m.start():e])
            out.append({'h2': mm.group(2), 'id': mm.group(1)}); i = e; continue
        d = 0
        for t in re.finditer(r'<article\b|</article>', seg[m.start():]):
            d += 1 if t.group(0) == '<article' else -1
            if d == 0: e = m.start() + t.end(); break
        out.append(node(seg[m.start():e])); i = e
    return out

def strseg(t):  # 묶음 안 글자 사이에 든 소제목 항목도 마디로
    return h4split(t) if H4.search(t) else [t]

def node(t):
    m = ART.match(t)
    if not m: raise ValueError('항목 모양이 다름: ' + t[:120])
    n = {}
    if m.group(3): n['id'] = m.group(3)
    if m.group(1).strip(): n['cls'] = m.group(1).strip()
    if m.group(4) is not None: n['title'] = m.group(4)
    body = m.group(5)
    if '<article' in body: n['parts'] = split(body)
    elif H4.search(body): n['parts'] = h4split(body)
    else: n['body'] = body
    return n

# 항목 본문 안에 소제목(h4 id)으로 들어간 항목: <div class="판 표시"><h4 id>제목</h4>본문</div> 또는 <h4 id>제목</h4>본문(다음 소제목 전까지)
H4 = re.compile(r'(?:<div class="([^"]*)">)?<h4 id="([^"]+)">(.*?)</h4>', re.S)
def h4split(body):
    out, i = [], 0
    ms = list(H4.finditer(body))
    for k, m in enumerate(ms):
        if m.start() > i: out.append(body[i:m.start()])
        nd = {'h4': True, 'id': m.group(2), 'title': m.group(3)}
        if m.group(1) is not None:
            e = body.index('</div>', m.end()); nd['div'] = m.group(1); nd['body'] = body[m.end():e]; i = e + 6
        else:
            e = ms[k + 1].start() if k + 1 < len(ms) else len(body); nd['body'] = body[m.end():e]; i = e
        out.append(nd)
    if i < len(body): out.append(body[i:])
    return out

def render(parts):
    o = []
    for p in parts:
        if isinstance(p, str): o.append(p); continue
        if 'h2' in p: o.append(f'<h2 class="subsec-title" id="{p["id"]}">{p["h2"]}</h2>'); continue
        if p.get('h4'):
            h = f'<h4 id="{p["id"]}">{p["title"]}</h4>{p["body"]}'
            o.append(f'<div class="{p["div"]}">{h}</div>' if 'div' in p else h); continue
        cls = ' ' + p['cls'] if p.get('cls') else ''
        idp = f' id="{p["id"]}"' if p.get('id') else ''
        tt = f'<h3 class="block-title">{p["title"]}</h3>' if 'title' in p else ''
        body = render(p['parts']) if 'parts' in p else p['body']
        o.append(f'<article class="rules-block{cls}"{idp}>{tt}<div class="block-body">{body}</div></article>')
    return ''.join(o)

def clsof(n): return ' '.join(x for x in (n.get('cls') or n.get('div') or '').split() if x != 'subcard')
def tocshown(n):
    title = n.get('title') or n.get('h2') or ''
    m = re.match(r'\s*\((\d+)\.(\d+)\)\s*', title)
    return ((' ' + title[m.end():]) if m else title), (f' value={m.group(2)}' if m else '')

def plain(t):  # 목차 data-title: 태그 벗긴 글자
    return html.unescape(re.sub(r'<[^>]+>', '', t)).strip()

def toc(parts):
    """목차: 단원 제목(h2)은 맨 위 단계, 그 아래 id 있는 항목, 묶음 안 항목은 한 단계 더 안쪽.
    ‘(1.3) 제목’처럼 번호가 붙은 항목은 번호 목록(ol, value)으로"""
    L = ['', '', '<ul>']
    def li(n, depth):
        if n.get('notoc'): return
        cls = n['tcls'] if 'tcls' in n else clsof(n)
        shown, val = tocshown(n)
        if 'ttitle' in n: shown, val = n['ttitle'], ''
        lic = f' class="{cls}"' if cls else ''
        dt = n['tdt'] if 'tdt' in n else html.escape(plain(shown), quote=True)
        L.append('\t' * depth + f'<li{lic}{val}><a class="idx-item {cls or " "}" href="#{n["id"]}" data-title="{dt}">{shown}</a></li>')
    def flat(ps):  # id 없는 묶음은 건너뛰고 그 안 항목을 같은 단계로. 하위 항목 없이 소제목 항목만 품은 항목은 소제목 항목을 같은 단계로
        for p in ps:
            if not isinstance(p, dict) or 'h2' in p: continue
            if p.get('id'): yield p
            if 'parts' in p and (not p.get('id') or p.get('tflat')): yield from flat(p['parts'])
    def sub(p): return 'parts' in p and not p.get('tflat')
    def kids(ps, depth):
        items = list(flat(ps))
        if not items: return
        ol = all(re.match(r'\s*\(\d+\.\d+\)', p.get('title') or '') for p in items)
        tag = 'ol' if ol else 'ul'
        L.append('\t' * depth + f'<{tag}>')
        for p in items:
            li(p, depth + 1)
            if sub(p): kids(p['parts'], depth + 1)
        L.append('\t' * depth + f'</{tag}>')
    # 맨 위: h2 단원별로 묶음
    groups, curh = [], None
    for p in parts:
        if not isinstance(p, dict): continue
        if 'h2' in p: curh = (p, []); groups.append(curh); continue
        if curh is None: curh = (None, []); groups.append(curh)
        curh[1].append(p)
    for h, ps in groups:
        if h is not None and not h.get('notoc'):
            li(h, 1); kids(ps, 1)
        else:
            for p in flat(ps):
                li(p, 1)
                if sub(p): kids(p['parts'], 1)
    L += ['</ul>', '', '', '']
    return '\n'.join(L)

def apply_c2(doc, ko_path=os.path.join(HERE, 'json', 'scenario_faq_ko.json')):
    """챕터 2 ‘FAQ’ 탭(『아컴 마도서』 FAQ, c2-faq-qNN): 룰링 편집기에서 고친 본문(KO[id].c2 = {anchor, body})으로 바꿈.
    사용자(12/12): 공식 FAQ를 포함한 모든 FAQ의 등록, 수정은 룰링 편집기에서 함 → 이 탭도 편집기 저장분이 원본.
    grimoire_generator.py도 chapters.html을 쓰기 전에 이 함수를 불러 덮어쓰지 않게 함."""
    if not os.path.exists(ko_path): return doc
    for k, o in json.load(open(ko_path, encoding='utf-8')).items():
        c2 = o.get('c2') if isinstance(o, dict) else None
        if not c2 or not re.fullmatch(r'c2-faq-q\d+', c2.get('anchor', '')) or not c2.get('body'): continue
        pat = re.compile(r'(<article class="rules-block entry" id="%s"><h3 class="block-title">.*?</h3><div class="block-body">)(.*?)(</div></article>)' % c2['anchor'], re.S)
        doc = pat.sub(lambda m: m.group(1) + c2['body'] + m.group(3), doc, count=1)
        if c2.get('title'):  # 제목도 편집기에서 고침
            doc = re.sub(r'(<article class="rules-block entry" id="%s"><h3 class="block-title">)(.*?)(</h3>)' % c2['anchor'], lambda m: m.group(1) + c2['title'] + m.group(3), doc, count=1, flags=re.S)
    return doc


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    doc = open(HUB, encoding='utf-8').read()
    if cmd == 'extract':
        for t in TABS:
            a, b = span(doc, CONTENT.format(t)); parts = split(doc[a:b])
            assert render(parts) == doc[a:b], t
            # 목차 쪽 판 표시(마지막으로 고친 판), 제목이 본문과 다르면 tcls, ttitle로 보관
            a2, b2 = span(doc, TOC.format(t))
            tc = {i: (c.strip(), tt, dt) for c, i, dt, tt in re.findall(r'<li[^>]*><a class="idx-item ([^"]*)" href="#([^"]+)" data-title="([^"]*)">(.*?)</a>', doc[a2:b2])}
            tl = [l.strip() for l in doc[a2:b2].split('\n') if l.strip()]
            for nd in walk(parts):  # 소제목 항목만 품은 항목: 목차에서 그 소제목들을 같은 단계에 두었으면 tflat
                if 'parts' in nd and not any(isinstance(x, dict) and not x.get('h4') for x in nd['parts']):
                    k = next((j for j, l in enumerate(tl) if f'href="#{nd["id"]}"' in l), None)
                    if k is not None and k + 1 < len(tl) and not tl[k + 1].startswith(('<ul>', '<ol>')): nd['tflat'] = True
            for nd in list(walk(parts)) + [p for p in parts if isinstance(p, dict) and 'h2' in p]:
                if nd['id'] not in tc: nd['notoc'] = True; continue
                c, tt, dt = tc[nd['id']]
                if c != clsof(nd): nd['tcls'] = c
                if tt != tocshown(nd)[0]: nd['ttitle'] = tt
                if dt != html.escape(plain(nd.get('ttitle') or tocshown(nd)[0]), quote=True): nd['tdt'] = dt
            json.dump({'tab': t, 'parts': parts}, open(os.path.join(HERE, 'json', f'hub_c1_{t}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(t, '항목', sum(1 for _ in walk(parts)))
        return
    for t in TABS:
        D = json.load(open(os.path.join(HERE, 'json', f'hub_c1_{t}.json'), encoding='utf-8'))
        a, b = span(doc, CONTENT.format(t)); doc = doc[:a] + render(D['parts']) + doc[b:]
        a, b = span(doc, TOC.format(t)); doc = doc[:a] + toc(D['parts']) + doc[b:]
    doc = apply_c2(doc)
    open(HUB, 'w', encoding='utf-8').write(doc)

def walk(parts):
    for p in parts:
        if isinstance(p, dict) and 'h2' not in p:
            if p.get('id'): yield p
            if 'parts' in p: yield from walk(p['parts'])

if __name__ == '__main__': main()
