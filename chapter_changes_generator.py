# -*- coding: utf-8 -*-
"""챕터 2 「챕터 1과 달라진 규칙」 하위 탭 생성기.

원본: raw/chapter1to2_changes.md (주제별 '## N. 제목', '**한 줄 요약:**', 4열 표, 13절 목록)
사용: python chapter_changes_generator.py [원본.md] [chapters.html]
chapters.html 안의 changes 패널(본문·목차)만 다시 만들고, 없으면 FAQ 패널 앞에 새로 넣습니다.
"""
import re, sys, html, os

CONTENT_TAG = '<div class="content-panel grimoire-list" data-sub="changes" data-ch="c2">'
TOC_TAG = '<div class="toc-panel toc" data-sub="changes" data-ch="c2">'
CONTENT_BEFORE = '<div class="content-panel grimoire-list" data-sub="faq" data-ch="c2">'
TOC_BEFORE = '<div class="toc-panel toc" data-sub="faq" data-ch="c2">'

def smart_quotes(t):
    """곧은 따옴표를 둥근 따옴표로: 앞이 줄 시작·공백·여는 괄호면 여는 따옴표, 아니면 닫는 따옴표."""
    def rep(m):
        i = m.start(); q = m.group(0)
        prev = t[i-1] if i else ' '
        opening = prev.isspace() or prev in '([{/·“‘—-'
        if q == '"': return '“' if opening else '”'
        return '‘' if opening else '’'
    return re.sub(r'["\']', rep, t)

def inline(t):
    t = html.escape(smart_quotes(t), quote=False)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'`([^`]+)`', r'\1', t)
    # 검토용 대조표 번호·부록 표시 제거
    t = re.sub(r'\s*\(대조표 부록 \d\)', '', t)
    t = re.sub(r'\s*#\d+', '', t)
    t = re.sub(r'\s*\(B\)', '', t)
    t = t.replace('●', '<span class="chg-mark sure" title="문구로 확인">●</span>')
    t = t.replace('◐', '<span class="chg-mark open" title="해석이 갈릴 수 있음">◐</span>')
    return t.strip()

def strip_q(t):
    """챕터 1·2 문구 칸: 인용 표시(곧은 큰따옴표)와 낫표 「」를 뺀다. 원문 안의 “ ”는 둔다."""
    return t.replace('"', '').replace('「', '').replace('」', '')

def parse(md):
    secs = []; cur = None; notes = None
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith('### 검토'): break
        if line.startswith('>') or line.startswith('# ') or line == '---': continue
        m = re.match(r'^## (\d+)\.\s*(.+)$', line)
        if m:
            cur = {'n': int(m.group(1)), 'title': m.group(2).strip(), 'summary': '', 'head': None, 'rows': [], 'intro': [], 'items': []}
            secs.append(cur); continue
        if cur is None: continue
        if line.startswith('**한 줄 요약:**'):
            cur['summary'] = line.split('**한 줄 요약:**', 1)[1].strip(); continue
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip('|').split('|')]
            if all(re.fullmatch(r':?-+:?', c) for c in cells): continue
            if cur['head'] is None: cur['head'] = cells
            else: cur['rows'].append(cells)
            continue
        if line.startswith('- '): cur['items'].append(line[2:]); continue
        if line.strip(): cur['intro'].append(line.strip())
    return secs

def build(secs):
    out = ['<div class="chapter-header"><h1>챕터 1과 달라진 규칙</h1>'
           '<p>챕터 1로 플레이하던 분을 위해, 챕터 2에서 달라지는 규칙만 주제별로 모았습니다. 그러나 이곳에 수록된 요소들이 모두 의도된 변경점인지는 보장하지 않으니, 참고하시기 바랍니다.</p>'
           '<p class="chg-legend"><span class="chg-mark sure">●</span> 문구로 확인된 변경 &nbsp; '
           '<span class="chg-mark open">◐</span> 문구는 바뀌었지만 결과는 해석이 갈릴 수 있는 변경</p></div>']
    toc = []
    for s in secs:
        sid = 'chg-%d' % s['n']
        out.append('<section class="ch2-section chg-section" id="%s"><h2 class="subsec-title">%d. %s</h2>' % (sid, s['n'], inline(s['title'])))
        body = []
        if s['summary']: body.append('<p class="chg-summary">%s</p>' % inline(s['summary']))
        for p in s['intro']: body.append('<p>%s</p>' % inline(p))
        if s['head']:
            hd = s['head']
            body.append('<table class="chg-table"><thead><tr>%s</tr></thead><tbody>' % ''.join('<th>%s</th>' % inline(h) for h in hd))
            rows = s['rows']
            for k, r in enumerate(rows, 1):
                r = [strip_q(c) if i in (1, 2) else c for i, c in enumerate(r)]
                # 같은 주제가 연달아 나오면 주제 칸을 병합(rowspan)
                same_prev = k > 1 and rows[k-2][0] == r[0]
                span = 1
                while k - 1 + span < len(rows) and rows[k - 1 + span][0] == r[0]: span += 1
                cells = ''
                for i, c in enumerate(r):
                    lab = html.escape(hd[i] if i < len(hd) else '')
                    if i == 0:
                        if same_prev: continue
                        cells += '<td class="chg-topic" data-label="%s"%s>%s</td>' % (lab, ' rowspan="%d"' % span if span > 1 else '', inline(c))
                    else:
                        cells += '<td data-label="%s">%s</td>' % (lab, inline(c))
                body.append('<tr id="%s-%d"%s>%s</tr>' % (sid, k, ' class="chg-cont"' if same_prev else '', cells))
            body.append('</tbody></table>')
        if s['items']:
            body.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % inline(i) for i in s['items']))
        out.append('<article class="rules-block entry chg-block"><div class="block-body">%s</div></article></section>' % ''.join(body))
        items = ''.join('<a class="idx-item" href="#%s-%d">%s</a>' % (sid, k, inline(r[0])) for k, r in enumerate(s['rows'], 1) if k == 1 or s['rows'][k-2][0] != r[0])
        toc.append('<div class="idx-section" data-section="%s"><div class="idx-section-title"><a class="sec-jump" href="#%s">%d. %s</a></div>%s</div>'
                   % (sid, sid, s['n'], inline(s['title']), items))
    return '\n'.join(out), '\n'.join(toc)

def put(doc, tag, before, nxt, inner):
    i = doc.find(tag)
    if i < 0:
        j = doc.find(before); assert j >= 0, '삽입 위치를 찾을 수 없음: ' + before
        return doc[:j] + tag + '\n' + inner + '\n</div>\n' + doc[j:]
    j0 = i + len(tag); j = doc.find(nxt, j0); assert j >= 0
    return doc[:i] + tag + '\n' + inner + '\n</div>\n' + doc[j:]

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'raw', 'chapter1to2_changes.md')
    target = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, 'chapters.html')
    secs = parse(open(src, encoding='utf-8').read())
    content, toc = build(secs)
    doc = open(target, encoding='utf-8').read()
    doc = put(doc, CONTENT_TAG, CONTENT_BEFORE, '<div class="content-panel', content)
    doc = put(doc, TOC_TAG, TOC_BEFORE, '<div class="toc-panel', toc)
    open(target, 'w', encoding='utf-8').write(doc)
    print('완료: 묶음 %d개, 항목 %d개 -> %s' % (len(secs), sum(len(s['rows']) for s in secs), target))

if __name__ == '__main__':
    main()
