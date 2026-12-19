#!/usr/bin/env python3
"""룰링 모음(rulings.html) 데이터 만들기.
입력: arkhamlcg-metadata(영문 FAQ, 정오, 시나리오), arkhamdb-json-data(카드, 조우 세트, ko 번역),
      사이트 json/faq.json(공식 FAQ 한국어판), 룰링 편집기가 저장한 json/scenario_faq_ko.json,
      json/arkhamdb_faq.json, json/korean_rulings.json, json/email_rulings.json(있으면).
출력: json/scenario_faq.json(페이지가 읽는 단일 파일).
사용: SETS_CSV=<기본판 2026 조우 세트 대응표.csv> python3 scenario_faq_generator.py META_DIR ADB_DIR SITE_DIR json/scenario_faq.json
"""
import html, json, glob, os, sys, hashlib, re

META, ADB, SITE, OUT = sys.argv[1:5]
J = lambda p: json.load(open(p, encoding='utf-8'))

# ---- 카드 ----
cards = {}
for p in glob.glob(f'{ADB}/pack/*/*.json'):
    for c in J(p):
        cards[c['code']] = c
        c['_text_en'] = c.get('text', ''); c['_name_en'] = c.get('name', ''); c['_flavor_en'] = c.get('flavor', '')
for p in glob.glob(f'{ADB}/translations/ko/pack/*/*.json'):
    for c in J(p):
        if c['code'] in cards:
            cards[c['code']].update({k: v for k, v in c.items() if k != 'code'} | {'_ko': True})
enc_ko = {e['code']: e['name'] for e in J(f'{ADB}/translations/ko/encounters.json')}
import csv as _csv
CSV = os.environ.get('SETS_CSV')
if CSV:  # 기본판(2026) 조우 세트 한글명(코보 최종본 대조 대응표)
    for r in _csv.DictReader(open(CSV, encoding='utf-8-sig')):
        enc_ko[r['ArkhamDB 코드']] = r['한글 명칭']
enc_en = {e['code']: e['name'] for e in J(f'{ADB}/encounters.json')}

# ---- 캠페인·시나리오 ----
camps = J(f'{META}/campaigns/campaigns.json')
scen = {s['code']: s for s in J(f'{META}/scenarios/scenarios.json')}
camp_ko = {x['code']: x.get('name') for x in J(f'{META}/translations/ko/campaigns.json')}
scen_ko = {x['code']: x.get('name') for x in J(f'{META}/translations/ko/scenarios.json')}
# 인쇄본(.po, 코보 최종본 대조) 확인된 이름이 우선
PRINT_KO = {'core_ch2': '잿불 결사단', 'core': '기본판(광신도의 밤)', 'spreading_flames': '번지는 불길',
            'smoke_and_mirrors': '연기 속 눈가림', 'tdc': '수몰된 도시',
            'tde_a': '꿈을 먹는 자 (A)', 'tde_b': '꿈을 먹는 자 (B)',  # 허브 표기
            'queen_of_ash': '잿불의 여왕', 'cob': '피의 자손',
            # 사용자 제공 공식 한글명(12/05)
            'the_blob_that_ate_everything': '모든 것을 집어삼켜버린 멍울', 'war_of_the_outer_gods': '이계신의 전쟁',
            'carnevale_of_horrors': '공포의 사육제', 'curse_of_the_rougarou': '루가루의 저주',
            'the_midwinter_gala': '한겨울밤의 축연', 'film_fatale': '필름 파탈', 'traces_to_nowhere': '증발해버린 흔적',
            'fhv': '헴록 베일의 축일'}  # 표기 ‘헴록’(사용자 12/20, ArkhamDB·메타의 ‘햄록’ 대신)
camp_of = {}
EXTRA = [('side_stories', 'Side Stories', '독립 시나리오 팩'), ('parallel', 'Parallel', '평행 조사자'),
         ('scenario_packs_ch2', 'Scenario Packs', '시나리오 팩'),
         ('investigator', 'Investigator Starter Decks', '초심자용 덱'), ('investigator_decks_ch2', 'Investigator Decks', '조사자 덱'),
         ('promotional', 'Promotional', '프로모')]  # 허브 표기(조사자 덱·프로모는 ArkhamDB 한국어)
for code, en, ko in EXTRA:
    camps.append({'code': code, 'name': en, 'cycle_code': code,
                  'scenarios': [x for x, v in scen.items() if v.get('cycle_code') == code]})
    PRINT_KO[code] = ko
for c in camps:
    for s in c['scenarios']:
        camp_of.setdefault(s, c['code'])
# cycles 코드 → 캠페인 코드 (FAQ의 cycles 필드)
cyc2camp = {c['cycle_code']: c['code'] for c in camps if c.get('cycle_code')}
cyc2camp.update({'tde': 'tde_a'})

# 조우 세트 → 시나리오
set_users = {}
for s in scen.values():
    for e in s['encounter_sets']:
        set_users.setdefault(e['code'], []).append(s['code'])

def sid(*parts):
    return hashlib.sha1('|'.join(parts).encode()).hexdigest()[:10]

items = []
def add(it): items.append(it)

ko_tr = {}
p = f'{SITE}/json/scenario_faq_ko.json'
if os.path.exists(p):
    ko_tr = J(p)
    # 편집기 검토 표시(ck)는 편집용이라 빼고, 그것만 있던 항목은 없앰
    for _k in list(ko_tr):
        if isinstance(ko_tr[_k], dict) and 'ck' in ko_tr[_k]:
            ko_tr[_k] = {a: b for a, b in ko_tr[_k].items() if a not in ('ck', 'at')} and {a: b for a, b in ko_tr[_k].items() if a != 'ck'}
            if not ko_tr[_k]: del ko_tr[_k]

def official(src, kind, label):
    for x in J(f'{META}/{src}'):
        q = x.get('question') or ''
        r = x.get('ruling') or ''
        it = {'id': sid(kind, q, r), 'kind': kind, 'q_en': q, 'a_en': r,
              'cite': x.get('citation') or x.get('date') or '', 'cards': x.get('card_codes', []),
              'scenarios': [], 'camps': [], 'via': []}
        for s in x.get('scenario_codes') or []:
            if s in scen: it['scenarios'].append(s)
        if not it['scenarios']:
            for cy in x.get('cycles') or []:
                if cy in cyc2camp: it['camps'].append(cyc2camp[cy])
        if it['id'] in ko_tr: it['ko'] = ko_tr[it['id']]
        add(it)

official('faqs/campaign_faq.json', 'faq', '공식 FAQ')
official('errata/campaign_errata.json', 'errata', '캠페인 정오')
official('faqs/rules_form_faq.json', 'rules', '규칙 문의 답변')
official('faqs/general_faq.json', 'general', '일반 FAQ')

# 『아컴 마도서』 FAQ(grimoire-*)는 허브 챕터 2 FAQ 탭(c2-faq-qNN)에 한국어가 있음: 순서대로 연결
_hub = open(f'{SITE}/chapters.html', encoding='utf-8').read()
_c2 = re.findall(r'<article class="rules-block entry" id="c2-faq-q(\d+)"><h3 class="block-title">(.*?)</h3><div class="block-body">(.*?)</div></article>', _hub, re.S)
_gr = [i for i in items if i['kind'] == 'general' and str(i['cite']).startswith('grimoire')]
for it in _gr:  # 영문 질문 속 ‘<small>(<i data-icon=…></i> 1)</small>’ 카드 번호 표기는 뺌(카드 링크로 충분)
    for f in ('q_en', 'a_en'): it[f] = re.sub(r"\s*<small>\((?:[^()]|<i [^>]*></i>)*\)</small>", '', it.get(f) or '')
for it, (n, tl, bd) in zip(_gr, _c2):
    it['ko_html'] = {'title': tl, 'body': bd, 'anchor': f'c2-faq-q{n}'}
    _c2o = (ko_tr.get(it['id']) or {}).get('c2')  # 룰링 편집기에서 고친 본문(hub_c1_tabs.apply_c2와 같음)
    if _c2o and _c2o.get('anchor') == f'c2-faq-q{n}' and _c2o.get('body'): it['ko_html']['body'] = _c2o['body']
    if _c2o and _c2o.get('anchor') == f'c2-faq-q{n}' and _c2o.get('title'): it['ko_html']['title'] = _c2o['title']

# 허브 수록 공식 FAQ 한국어판(기존 사이트 데이터)
def _qa_split(v):
    """질문과 답변이 text 하나에 'Q: … A: …'로 붙어 있는 항목은 나눔(질문 칸 왼쪽 세로 바가 보이도록)"""
    q, a = v.get('question_text', ''), v.get('answer_text') or v.get('text', '')
    m = None if q else re.match(r'\s*Q\s*[:.：]\s*', a)
    if m:
        t = a[m.end():].replace('\r\n', '\n')
        sep = re.search(r'\n\s*A\s*[:.：]\s*', t) or re.search(r'\n(?=\s*(?:○|1\)))', t)
        if sep: q, a = t[:sep.start()].strip(), t[sep.end():].strip()
    return q, a
for k, v in J(f'{SITE}/json/faq.json').items():
    # card_list에 본문과 무관한 카드가 섞인 경우가 많음: 본문에 이름이 나오는 카드가 하나라도 있으면, 이름이 안 나오는 카드는 뺌
    _txt = re.sub(r'\s', '', (v.get('question_text') or '') + (v.get('answer_text') or v.get('text') or ''))
    _cl = [c for c in v.get('card_list', []) if c]
    _named = [c for c in _cl if (cards.get(c) or {}).get('name') and re.sub(r'\s', '', cards[c]['name']) in _txt]
    if _named: v = dict(v, card_list=_named)
    _q, _a = _qa_split(v)
    add({'id': k, 'kind': 'cafe', 'cite': k, 'date': v.get('date', ''),
         'q_ko': _q, 'a_ko': _a,
         'cards': v.get('card_list', []), 'scenarios': [], 'camps': [], 'via': []})
    if k in ko_tr and (ko_tr[k].get('v') or ko_tr[k].get('cm')): items[-1]['ko'] = {'v': ko_tr[k].get('v', ''), 'why': ko_tr[k].get('why', ''), 'cm': ko_tr[k].get('cm', '')}
    # 룰링 편집기에서 고친 한국어 문구(KO[id].q, a)가 있으면 그것으로 실음
    if k in ko_tr and ((isinstance(ko_tr[k].get('a'), str) and ko_tr[k]['a'].strip()) or (isinstance(ko_tr[k].get('q'), str) and ko_tr[k]['q'].strip())):
        items[-1]['q_ko'], items[-1]['a_ko'] = ko_tr[k].get('q', ''), ko_tr[k].get('a', '')

# 허브 FAQ의 일반 규칙 항목 셋은 card_list가 바로 앞 항목과 어긋나 있음(예: ‘전용 카드’ 항목에 ‘자동 성공/실패’ 규칙 카드들이 붙음).
# 첫 카드만 남기고 나머지 카드는 실제 내용이 맞는 항목으로 옮김
CAFE_CARD_FIX = {'코_0009': '코_0007', '코_0112': '코_0110', '코_0038': '코_0036'}
_cafe = {i['id']: i for i in items if i['kind'] == 'cafe'}
for _src, _dst in CAFE_CARD_FIX.items():
    if _src in _cafe and _dst in _cafe and len(_cafe[_src]['cards']) > 1:
        _extra = _cafe[_src]['cards'][1:]
        _cafe[_src]['cards'] = _cafe[_src]['cards'][:1]
        _cafe[_dst]['cards'] = list(dict.fromkeys(_cafe[_dst]['cards'] + _extra))

def adb_text(r):
    """ArkhamDB 룰링 html → 허브 표기: 문단/항목은 줄바꿈, strong→b, em→i, 취소선(s/del) 유지,
    카드 링크 → [이름](/card/코드), 아이콘 span → [기호]. 삽화가 표기 정정 안내(NB) 문단은 룰링이 아니라 뺌."""
    h = r.get('html') or ''
    if not h:
        s = r.get('text', '')
        s = re.sub(r'<span class="icon-([a-z_]+)"></span>', r'[\1]', s)
        s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
        return re.sub(r'(?m)^\s*-\s+', '', s)
    h = re.sub(r'<span class="icon-([a-z_]+)"[^>]*></span>', r'[\1]', h)
    h = re.sub(r'<a href="(?:https?://(?:[a-z]+\.)?arkhamdb\.com)?/card/([0-9a-z]+)"[^>]*>(.*?)</a>', r'[\2](/card/\1)', h, flags=re.S)
    h = re.sub(r'<a href="([^"]+)"[^>]*>', r'<a href="\1">', h)
    h = re.sub(r'</?strong>', lambda m: m.group(0).replace('strong', 'b'), h)
    h = re.sub(r'</?em>', lambda m: m.group(0).replace('em', 'i'), h)
    h = re.sub(r'</?del>', lambda m: m.group(0).replace('del', 's'), h)
    h = re.sub(r'<br\s*/?>|</li>|</p>', '\n', h)
    h = re.sub(r'</?(ul|ol|li|p)[^>]*>', '', h)
    h = re.sub(r'</?span[^>]*>', '', h)
    h = html.unescape(h)
    paras = [x.strip() for x in h.split('\n') if x.strip()]
    paras = [x for x in paras if not re.search(r'misattributed illustrators', x)]
    return '\n'.join(paras)

def _hkey(p):
    p = re.sub(r'\[([^\]]+)\]\(/card/[^)]+\)', r'\1', p); p = re.sub(r'<[^>]+>', '', p).replace('**', '')
    return re.sub(r'\s+', ' ', re.sub(r'^\s*-\s+', '', p)).strip()[:60]
_hubref = {}  # 허브 항목 id → 그 항목을 실을 카드들
# ArkhamDB 카드별 룰링(룰링 편집기가 json/arkhamdb_faq.json에 저장). 판정·번역은 scenario_faq_ko.json
_adb = f'{SITE}/json/arkhamdb_faq.json'
if os.path.exists(_adb):
    for code, lst in J(_adb).items():
        if code.startswith('_'): continue
        for r in lst:
            it = {'id': r['id'], 'kind': 'adb', 'q_en': '', 'a_en': adb_text(r), 'cite': (r.get('updated') or '')[:10],
                  'cards': [code], 'scenarios': [], 'camps': [], 'via': []}
            if r['id'] in ko_tr:
                it['ko'] = {k: v for k, v in ko_tr[r['id']].items() if k not in ('hide', 'hubp', 'show')}
                # 룰링 편집기에서 ‘공식 FAQ와 중복’으로 체크한 문단(KO[id].hide), 허브 FAQ 탭이나 규칙 보충 해설과 같다고 이은 문단(KO[id].hubp: {문단 앞 60자: 허브 항목 id})은 뺌
                _hubp = ko_tr[r['id']].get('hubp') or {}
                _hide = set(ko_tr[r['id']].get('hide') or []) | set(_hubp)
                if _hide: it['a_en'] = '\n'.join(p for p in it['a_en'].split('\n') if _hkey(p) not in _hide)
                # 뺀 문단 대신 그 허브 항목을 이 카드 페이지에 실음(아래 ‘허브 항목’)
                for _h in _hubp.values(): _hubref.setdefault(_h, []).append(code)
            add(it)

# FFG 규칙팀 이메일 답변(email_rulings_import.py가 json/email_rulings.json으로 만듦). 번역·판정·정정 표시는 scenario_faq_ko.json
_mail = f'{SITE}/json/email_rulings.json'
if os.path.exists(_mail):
    for r in J(_mail):
        it = {'id': r['id'], 'kind': 'mail', 'q_en': '', 'a_en': r.get('text', ''), 'cite': r.get('date', ''),
              'cards': r.get('cards', []), 'scenarios': [], 'camps': [], 'via': [],
              'sum': r.get('sum', ''), 'links': r.get('links', []), 'adbdup': bool(r.get('adb'))}
        if r['id'] in ko_tr: it['ko'] = ko_tr[r['id']]
        add(it)

# 직접 추가한 항목(룰링 편집기가 json/korean_rulings.json에 저장): 한국어판 정오, 룰링, 공식 FAQ, 규칙 보충 해설, 커뮤니티 룰링(이메일, 디스코드)
_kor = f'{SITE}/json/korean_rulings.json'
if os.path.exists(_kor):
    for c in J(_kor):
        if not (c.get('a') or '').strip(): continue
        # camp: 캠페인 코드(그 캠페인 공통) 또는 general_all/general_c1/general_c2(목차 맨 위 ‘범용 규칙’)
        _camps = [c['camp']] if c.get('camp') in {x['code'] for x in camps} | {'general_all', 'general_c1', 'general_c2'} else []
        if c.get('sub') in ('이메일', '디스코드', 'ArkhamDB'):
            # 편집기에서 직접 추가한 커뮤니티 룰링(FFG 이메일 답변, 디스코드 답변): 수집본 이메일 답변(kind 'mail')과 똑같이 보임. ch='discord'면 출처 줄이 ‘디스코드 답변’
            it = {'id': c['id'], 'kind': 'mail', 'q_en': '', 'a_en': '', 'cite': c.get('date', ''), 'cards': c.get('cards', []),
                  'scenarios': [c['scen']] if c.get('scen') in scen else [], 'camps': _camps, 'via': [],
                  'ko': {'q': c.get('q', ''), 'a': c.get('a', ''), 'tr': 'reviewed', 'at': c.get('at', '')}}
            if c.get('sub') == '디스코드': it['ch'] = 'discord'
            if c.get('sub') == 'ArkhamDB': it['_toadb'] = True  # ArkhamDB 룰링으로 보임(빈 영문 adb를 지우는 단계 뒤에 바꿈)
        else:
            # sub: 정오, 룰링(한국어판 전용), 디자이너(번역 시 디자이너 질의응답), 공식FAQ(공식 FAQ로 보임), 보충해설(규칙 보충 해설로 보임)
            _k = {'공식FAQ': 'cafe', '보충해설': 'notes'}.get(c.get('sub'), 'kor')
            _cite = c.get('src') or {'cafe': c['id'], 'notes': '규칙 보충 해설'}.get(_k) or ('번역 시 디자이너 질의응답' if c.get('sub') == '디자이너' else '한국어판 ' + c.get('sub', '정오'))
            it = {'id': c['id'], 'kind': _k, 'cite': _cite,
                  'q_ko': c.get('q', ''), 'a_ko': c.get('a', ''), 'cards': c.get('cards', []),
                  'scenarios': [c['scen']] if c.get('scen') in scen else [], 'camps': _camps, 'via': []}
            if c.get('src'): it['src'] = c['src']
            if _k == 'kor': it['sub'] = c.get('sub') or '정오'  # 룰링 모음 출처 순서(정오는 공식 쪽, 디자이너, 번역자 답변은 뒤)
        # 판정, 사유, 코멘트는 다른 항목처럼 scenario_faq_ko.json에서(원문 qe, ae는 편집기 보관용이라 싣지 않음)
        _o = ko_tr.get(c['id']) or {}
        if _o.get('v') or _o.get('cm'): it['ko'] = {**it.get('ko', {}), 'v': _o.get('v', ''), 'why': _o.get('why', ''), 'cm': _o.get('cm', '')}
        add(it)

# ArkhamDB 룰링 중 같은 카드의 FFG 판정(공식 FAQ, 정오, 규칙 문의 답변, 일반 FAQ)을 그대로 옮겨 적은 문단은 뺌
# (영문 4단어 묶음이 40% 이상 겹치면 중복), ‘FAQ 정오를 카드 문구에 반영했다’는 ArkhamDB 안내(NB) 문단도 뺌
def _norm(s): return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', re.sub(r'<[^>]+>|\[([^\]]+)\]\(/card/[^)]+\)', r'\1', s.lower()))).strip()
def _sh(s, n=4):
    w = _norm(s).split(); return {' '.join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}
_offsh = {}
for i in items:
    if i['kind'] in ('faq', 'errata', 'rules', 'general'):
        S = _sh((i.get('q_en') or '') + ' ' + (i.get('a_en') or ''))
        for c in set(i['cards']): _offsh.setdefault(c, []).append((i['id'], S))
def _hubnodes():
    out = {}
    for t in ('faq', 'notes'):
        f = f'{SITE}/json/hub_c1_{t}.json'
        if not os.path.exists(f): continue
        def w(ps, path):
            for p in ps:
                if not isinstance(p, dict) or 'h2' in p or p.get('src'): continue  # src: 편집기가 다른 항목을 이 탭에 실으려고 만든 사본
                if p.get('id') and 'body' in p: out[p['id']] = (t, p, path)
                # 묶음(parts) 머리글에 문답이 든 경우(예: faq-FAQ120, faq-FAQ_TFA): 머리글 글을 본문으로 봄
                elif p.get('id') and 'parts' in p:
                    lead = ''.join(x for x in p['parts'] if isinstance(x, str))
                    if re.sub(r'<[^>]+>|\s', '', lead): out[p['id']] = (t, dict(p, body=lead), path)
                if 'parts' in p: w(p['parts'], path + ([p['title']] if p.get('title') else []))
        w(J(f)['parts'], [])
    return out
_hn = _hubnodes()
DUP_REPORT = []
_hubsh = []  # (허브 FAQ 탭 id, 그 항목과 이어진 FFG 일반 FAQ 영문 묶음)
# json/general_hub.json: {FFG 일반 FAQ 항목 id: 같은 문답을 실은 허브 챕터 1 FAQ 탭 항목 id} (2026/12/10 문맥 대조).
# 이 일반 FAQ 항목은 따로 싣지 않고 허브 항목으로 합침(카드, 캠페인은 허브 항목이 이어받음). 한국어는 허브 FAQ 탭 하나에서만 고침
_ghub = J(f'{SITE}/json/general_hub.json') if os.path.exists(f'{SITE}/json/general_hub.json') else {}
# json/cafe_hub.json: {허브 공식 FAQ 한국어판(cafe) 항목 id: 같은 판정을 실은 허브 FAQ 탭 항목 id} (2026/12/10 문맥 대조). cafe 항목도 허브 항목으로 합침
_chub = J(f'{SITE}/json/cafe_hub.json') if os.path.exists(f'{SITE}/json/cafe_hub.json') else {}
_gdup0 = J(f'{SITE}/json/general_cafe_dup.json') if os.path.exists(f'{SITE}/json/general_cafe_dup.json') else {}
for _g, _c in _gdup0.items():
    if _c in _chub: _ghub.setdefault(_g, _chub[_c])
# json/same_ruling.json: {항목 id: 같은 판정의 허브 탭 항목 id 또는 룰링 모음 항목 id} (문맥 대조)
_same = {k: v for k, v in (J(f'{SITE}/json/same_ruling.json') if os.path.exists(f'{SITE}/json/same_ruling.json') else {}).items() if not k.startswith('_')}
_gdup = dict(_gdup0)
# 룰링 편집기 ‘같은 판정’ 칸(KO[id].same: 이을 항목 id, 빈 글자=잇지 않음)이 위 연결 파일들보다 우선(사용자 12/17: 같은 판정은 편집기에서 잇고 끊음)
for _id, _o in ko_tr.items():
    if not isinstance(_o, dict) or 'same' not in _o: continue
    for _m in (_ghub, _chub, _same, _gdup): _m.pop(_id, None)
    if _o['same']: _same[_id] = _o['same']
_campset = {x['code'] for x in camps} | {'general_all', 'general_c1', 'general_c2'}
def _place(it, o):  # 편집기 ‘실리는 곳’(KO[id].ocards/olinks/oplaces, 예전 ocamp/oscen)을 항목에 적용
    if not any(k in o for k in ('ocards', 'olinks', 'oplaces', 'ocamp', 'oscen')): return
    it.setdefault('orig', {'cards': list(it['cards']), 'camps': list(it['camps']), 'scen': list(it['scenarios'])})  # 편집기의 ‘자동으로 되돌리기’용
    if isinstance(o.get('ocards'), list): it['cards'] = [c for c in o['ocards'] if c]
    if isinstance(o.get('olinks'), list):
        rel = [c for c in o['olinks'] if c and c not in it['cards']]
        if rel: it['rel'] = rel
    if isinstance(o.get('oplaces'), list):
        it['camps'] = [x for x in o['oplaces'] if x in _campset]
        it['scenarios'] = [x for x in o['oplaces'] if x in scen]
    else:
        if o.get('ocamp') in _campset and o['ocamp'] not in it['camps']: it['camps'] = [o['ocamp']]
        if o.get('oscen') in scen: it['scenarios'] = [o['oscen']]
LINKED = []  # 같은 판정으로 다른 항목에 이어 따로 싣지 않는 항목(편집기 목록에서 고치고 연결을 바꿀 수 있게 내보냄)
def _link(i, to):
    LINKED.append(dict(i, to=to))
for i in items:
    if i['kind'] == 'general' and _ghub.get(i['id']) in _hn:
        _hubsh.append((_ghub[i['id']], _sh((i.get('q_en') or '') + ' ' + (i.get('a_en') or ''))))
for i in items:
    if i['kind'] != 'adb': continue
    keep = []
    _show = set((ko_tr.get(i['id']) or {}).get('show') or [])  # 룰링 편집기에서 자동 제외를 푼 문단(KO[id].show: 문단 앞 60자)
    for para in i['a_en'].split('\n'):
        if _hkey(para) in _show: keep.append(para); continue
        # ArkhamDB가 취소선(<s>, <del>)으로 그은 부분은 뒤집히거나 대체된 룰링이라 뺌(사용자 12/10 ‘정리’)
        _p0 = para; _st = re.sub(r'<(s|del|strike)>.*?</\1>', '', para, flags=re.S)
        if _st != para:
            if not re.sub(r'<[^>]+>|[\s\-]', '', _st): DUP_REPORT.append((i['cards'][0], '취소선', para)); continue
            _p0 = _st.strip()  # 일부만 그은 문단은 중복 대조를 원문으로 다 마친 뒤 맨 끝에서 그은 부분만 지움
        if re.match(r'(<b>)?NB:(</b>)?\s*ArkhamDB now incorporates errata', para): DUP_REPORT.append((i['cards'][0], 'ArkhamDB 안내', para)); continue
        # 비공식 룰링 끝에 ‘이 내용은 아래 FAQ에서 더 명확해짐’이라고 적힌 문단은 바로 아래 공식 FAQ 문단(공식 FAQ 항목으로 실림)이 대신함.
        # ‘Some of this…’(일부만 FAQ로 정리)처럼 FAQ에 없는 내용이 남는 문단은 그대로 둠
        if re.search(r'This is further clarified in FAQ v[\d.]+ below\.?\s*$', re.sub(r'<[^>]+>', '', _p0).strip()): DUP_REPORT.append((i['cards'][0], '공식 FAQ로 대체', para)); continue
        s = _sh(para); best = (0, '')
        for s_ in ([s, _sh(_p0)] if _p0 != para else [s]):  # 취소선을 벗긴 문단으로도 FFG 판정과 대조
            if len(s_) < 3: continue
            for c in i['cards']:
                for oid, S in _offsh.get(c, []):
                    r = len(s_ & S) / len(s_)
                    if r > best[0]: best = (r, oid)
        if best[0] >= 0.4: DUP_REPORT.append((i['cards'][0], f'중복({best[1]}, {best[0]:.0%})', para)); continue
        # 다른 카드의 FFG 일반 FAQ와 같고, 그 FAQ가 허브 FAQ 탭 항목(번역 초안 출처 메모 faq-…)과 이어져 있으면 그 허브 항목으로 병합
        if len(s) >= 3:
            hb = max(((len(s & S) / len(s), h) for h, S in _hubsh), default=(0, ''))
            if hb[0] >= 0.4:
                DUP_REPORT.append((i['cards'][0], f'허브 {hb[1]}({hb[0]:.0%})', para)); _hubref.setdefault(hb[1], []).extend(i['cards']); continue
        keep.append(para)
    i['a_en'] = '\n'.join(keep)
# ArkhamDB 룰링 중 같은 카드의 허브 FAQ 한국어판(cafe)이 이미 번역해 실은 문단도 뺌.
# json/adb_ko_dup.json: {문단 앞부분(태그·카드 링크 벗긴 글자, 80자까지): [그 문단을 번역한 허브 FAQ 항목 id]} (2026/12/08 수작업 대조)
_kodup = J(f'{SITE}/json/adb_ko_dup.json') if os.path.exists(f'{SITE}/json/adb_ko_dup.json') else {}
_cafe_by_card = {}
for i in items:
    if i['kind'] == 'cafe':
        for c in i['cards']: _cafe_by_card.setdefault(c, set()).add(i['id'])
def _pkey(p): return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', re.sub(r'\[([^\]]+)\]\(/card/[^)]+\)', r'\1', p))).strip()
for i in items:
    if i['kind'] != 'adb' or not _kodup: continue
    have = set().union(*[_cafe_by_card.get(c, set()) for c in i['cards']])
    if not have: continue
    keep = []
    _show = set((ko_tr.get(i['id']) or {}).get('show') or [])  # 룰링 편집기에서 자동 제외를 푼 문단(KO[id].show: 문단 앞 60자)
    for para in i['a_en'].split('\n'):
        if _hkey(para) in _show: keep.append(para); continue
        k = _pkey(para)
        hit = next((ids for pre, ids in _kodup.items() if k.startswith(pre) and have & set(ids)), None)
        if hit: DUP_REPORT.append((i['cards'][0], '허브 FAQ 한국어판(' + ', '.join(sorted(have & set(hit))) + ')', para)); continue
        keep.append(para)
    i['a_en'] = '\n'.join(keep)
# 그은 부분을 지우고 ‘NB ruling overturned by erratum, above:’, ‘OVERWRITTEN BY OFFICIAL FAQ BELOW’처럼 뒤집혔다는 안내만 남은 짧은 문단은 뺌
def _stub(p):
    t = re.sub(r'<[^>]+>', '', p).strip()
    return len(t) < 60 and re.search(r'overturned|overwritten', t, re.I)
# 남은 문단에서 취소선 부분만 지움(편집기 hide 키와 중복 대조는 원문 기준으로 이미 끝남)
for i in items:
    if i['kind'] == 'adb' and re.search(r'<(s|del|strike)>', i['a_en']):
        i['a_en'] = '\n'.join(p for p in (re.sub(r'<(s|del|strike)>.*?</\1>', '', p, flags=re.S).strip() for p in i['a_en'].split('\n')) if p and not _stub(p))

# 일반 FAQ 중 허브 공식 FAQ 한국어판(json/faq.json)에 같은 문답이 이미 있는 것은 뺌(사용자 결정 2026/12/08: 공식 FAQ 쪽만 남김)
# (ArkhamDB 문단 중복 제거가 이 항목들과 대조한 뒤에 뺌) json/general_cafe_dup.json: {일반 FAQ 항목 id: 같은 내용의 공식 FAQ 항목 id}
# 룰링 편집기에서 지운 항목(KO[id].del, 사용자 12/17: 정본은 편집기. 출처에서 받은 항목도 지울 수 있음)
# 같은 판정으로 이은 항목은 지워도 그 카드, 실릴 곳은 이은 곳에 남김(‘같은 판정’ 줄에서만 빠짐)
# norm: 편집기 ‘어디에 실을까요’에서 룰링 모음을 끈 항목(허브 탭에만 싣는 등). 지운 항목과 같이 빼되, 이은 곳에 카드를 넘기는 것은 남김
_off = lambda i: ((ko_tr.get(i['id']) or {}).get('del') or (ko_tr.get(i['id']) or {}).get('norm')) and not (i['id'] in _same or (i['kind'] == 'general' and (i['id'] in _gdup or i['id'] in _ghub)) or (i['kind'] == 'cafe' and i['id'] in _chub))
REMOVED = [dict(i) for i in items if _off(i)]  # 편집기 목록에는 남겨 되살리거나 다시 켤 수 있게 내보냄(D.removed)
items[:] = [i for i in items if not _off(i)]
# 같은 판정으로 잇는 항목은 합치기 전에 그 항목의 ‘실리는 곳’부터 적용(이은 쪽이 그 카드, 실릴 곳을 이어받음)
for i in items:
    if i['id'] in _same or i['id'] in _gdup or i['id'] in _ghub or i['id'] in _chub: _place(i, ko_tr.get(i['id']) or {})
for i in items:
    if i['kind'] == 'general' and i['id'] in _gdup: _link(i, _gdup[i['id']])
items[:] = [i for i in items if not (i['kind'] == 'general' and i['id'] in _gdup)]
_hubcamp, _hubscen, _huben, _hubko = {}, {}, {}, {}
def _tohub(i):
    _h = (_ghub if i['kind'] == 'general' else _chub if i['kind'] == 'cafe' else {}).get(i['id']) or _same.get(i['id'])
    return _h if _h and _h.split('#')[0] in _hn else None
# 룰링 모음 항목끼리 같은 판정: 왼쪽은 빼고 오른쪽이 카드, 실릴 곳을 이어받음. 오른쪽에 한국어가 없으면 왼쪽 한국어를 씀
_byid = {i['id']: i for i in items}
for _a, _b in _same.items():
    if _b.split('#')[0] in _hn or _a not in _byid or _b not in _byid: continue
    A, B = _byid[_a], _byid[_b]
    for f in ('cards', 'scenarios', 'camps'): B[f] = list(dict.fromkeys((B.get(f) or []) + (A.get(f) or [])))
    if B.get('pcards') is not None or A.get('pcards'): B['pcards'] = list(dict.fromkeys((B.get('pcards') or B['cards']) + (A.get('pcards') or A['cards'])))
    ka, kb = A.get('ko') or {}, B.get('ko') or {}
    if B['kind'] not in ('cafe', 'kor') and not (kb.get('a') or '').strip() and (ka.get('a') or '').strip():
        B['ko'] = {**kb, 'q': ka.get('q', ''), 'a': ka['a'], 'tr': ka.get('tr', 'draft')}
    B.setdefault('same', []).append(_a)
for i in items:
    if i['id'] in _same and _same[i['id']] in _byid: _link(i, _same[i['id']])
items[:] = [i for i in items if not (i['id'] in _same and _same[i['id']] in _byid)]
for i in items:
    _h = _tohub(i)
    if not _h: continue
    _k = i.get('ko') or {}
    if _k.get('v') == 'caution' or _k.get('cm'):  # 합친 항목의 ‘주의’ 판정, 아컴파일즈 코멘트는 허브 항목으로 옮김
        _o = _hubko.setdefault(_h, {})
        if _k.get('v') == 'caution': _o['v'] = 'caution'
        if _k.get('cm'): _o['cm'] = ((_o.get('cm') or '') + '\n' + _k['cm']).strip()
    _hubref.setdefault(_h, []).extend(i['cards']); _hubcamp.setdefault(_h, []).extend(i.get('camps') or []); _hubscen.setdefault(_h, []).extend(i.get('scenarios') or [])
    if i['kind'] in ('general', 'faq', 'rules', 'errata', 'mail', 'adb'): _huben.setdefault(_h, []).append({'id': i['id'], 'q': i.get('q_en') or '', 'a': i.get('a_en') or '', 'cite': i.get('cite')})
    else: _huben.setdefault(_h, []).append({'id': i['id'], 'ko': True, 'q': i.get('q_ko') or '', 'a': i.get('a_ko') or ''})
for i in items:
    if _tohub(i): _link(i, _tohub(i))
items[:] = [i for i in items if not _tohub(i)]
items = [i for i in items if not (i['kind'] == 'adb' and not i['a_en'].strip())]
if os.environ.get('DUP_REPORT'):
    with open(os.environ['DUP_REPORT'], 'w', encoding='utf-8') as fh:
        fh.write('# ArkhamDB 룰링에서 뺀 문단\n\n카드 | 이유 | 문단\n---|---|---\n')
        for c, why, para in DUP_REPORT: fh.write(f"{c} {(cards.get(c) or {}).get('name','')} | {why} | {para[:300].replace('|','/')}\n")
print('ArkhamDB 중복/안내 문단 제외', len(DUP_REPORT))

# 허브 챕터 1 FAQ 탭, 규칙 보충 해설 탭 항목을 카드 페이지에 싣기(ArkhamDB 문단이 그 항목과 같아 병합한 경우). 원본은 json/hub_c1_*.json
def _qpart(body, n):  # 본문의 n번째 문답(질문 문단부터 다음 질문 문단 앞까지)
    pos = [m.start() for m in re.finditer(r'<p class="question[" ]', body)]
    if n < 1 or n > len(pos): return body
    return body[pos[n - 1]:pos[n] if n < len(pos) else len(body)]
# 편집기에서 허브 탭 항목의 실리는 곳을 정했으면(KO[허브 id].ocards/oplaces 등, 다른 항목과 같은 칸) 합친 룰링이 없어도 싣고,
# 문답별로 나뉘어 실리던 항목은 하나로 모아 그 칸대로 실음
_HUBO = ('ocards', 'olinks', 'oplaces', 'ocamp', 'oscen')
for _b in _hn:
    if not any(k in (ko_tr.get(_b) or {}) for k in _HUBO): continue
    _ps = [h for h in list(_hubref) if h.partition('#')[0] == _b]
    _all = [c for h in _ps for c in _hubref.pop(h)]
    for f in (_hubscen, _hubcamp, _huben, _hubko):
        _v = [f.pop(h) for h in _ps if h in f]
        if _v: f[_b] = ({k: v for d in _v for k, v in d.items()} if isinstance(_v[0], dict) else [x for l in _v for x in l])
    _hubref[_b] = _all
for _h, _cs in _hubref.items():
    _base, _, _n = _h.partition('#')
    if _base not in _hn: continue
    _t, _p, _path = _hn[_base]
    _body = _qpart(_p['body'], int(_n)) if _n else _p['body']
    if _n: _body = re.sub(r'\s*</div>\s*$', '', _body)
    add({'id': 'hub:' + _h, 'kind': 'hub', 'tab': _t, 'anchor': _base, 'title': _p.get('title', ''), 'body': re.sub(r'\s*<p class="cite">.*?</p>', '', _body, flags=re.S),
         'cite': _h, 'cards': sorted(set(_cs), key=_cs.index), 'scenarios': sorted(set(_hubscen.get(_h, []))), 'camps': sorted(set(_hubcamp.get(_h, []))), 'via': [], 'en': _huben.get(_h, []), **({'ko': _hubko[_h]} if _h in _hubko else {})})
    _o = ko_tr.get(_base) or {}  # 편집기에서 허브 탭 항목에 단 판정, 사유, 코멘트(룰링 모음에 적용)
    if any(_o.get(f) for f in ('v', 'cm', 'okind', 'odate')): items[-1]['ko'] = {**(items[-1].get('ko') or {}), **{f: _o[f] for f in ('v', 'why', 'cm', 'okind', 'odate') if _o.get(f)}}

# 허브 탭 항목도 지우거나 룰링 모음을 끄면 카드 페이지에 싣지 않음
items[:] = [i for i in items if not (i['kind'] == 'hub' and any((ko_tr.get(i['anchor']) or {}).get(f) for f in ('del', 'norm')))]

# 귀속 바꾸기(룰링 편집기의 ‘허브에서 실리는 곳’ 목록, KO[id]에 저장). 자동 연결 대신 사람이 정한 대로 붙임
#   ocards: 페이지에 싣는 카드(순서대로, 맨 앞이 대표 카드), olinks: ‘연관된 카드’로만 보일 카드,
#   oplaces: 실을 곳(캠페인 코드, general_all/general_c1/general_c2, 시나리오 코드) 목록. 자동으로 걸린 캠페인, 시나리오를 대신함
#   ocamp, oscen: 예전 방식(캠페인 하나, 시나리오 하나). oplaces가 없을 때만 씀
for it in items:
    if it.get('orig'): continue  # 합치기 전에 이미 적용
    _place(it, ko_tr.get(it['anchor'] if it['kind'] == 'hub' and it['id'] == 'hub:' + it.get('anchor', '') else it['id']) or {})

# 카드 → 조우 세트 → 시나리오 연결
for it in items:
    for code in it['cards']:
        c = cards.get(code) or cards.get(re.sub(r'[ab]$', '', code))
        if not c or not c.get('encounter_code'): continue
        users = set_users.get(c['encounter_code'], [])
        for s in users:
            if s not in it['scenarios']:
                it['scenarios'].append(s)
                it['via'].append([s, c['encounter_code']])

# 시나리오에도, 캠페인에도 안 걸린 항목은 버림(일반 FAQ의 플레이어 카드 전용 등)
for it in items:
    pc = []
    for code in it['cards']:
        c = cards.get(code) or cards.get(re.sub(r'[ab]$', '', code))
        if c and not c.get('encounter_code') and c.get('type_code') not in ('scenario', 'act', 'agenda', 'location', 'story', 'key') and code not in pc:
            pc.append(code)
    it['pcards'] = pc
items = [i for i in items if i['scenarios'] or i['camps'] or i['pcards']]

# 쓰인 카드만 추려 내보냄. 조우 카드는 이름·특성·유형·세트만(저작권: 시나리오 참조 카드 예외는 본문 미사용)
used = {c for i in items + LINKED + REMOVED for c in i['cards'] + i.get('rel', [])}
# 한국어 본문에 [card:번호]나 [이름](/card/번호)로 적은 카드도 이름, 기호를 보이게 함께 내보냄
for i in items:
    _t = json.dumps([i.get('ko') or {}, i.get('q_ko', ''), i.get('a_ko', '')], ensure_ascii=False)
    used |= set(re.findall(r'\[card:([0-9a-z]+)', _t)) | set(re.findall(r'\]\(/card/([0-9a-z]+)\)', _t))
# 허브 본문(HTML) 속 ‘이름(기호 번호)’ 카드 표기도 점선 링크가 되도록 그 카드를 cards에 넣음(rulings.html linkCards)
_SYMP = {'symbol-core': '01', 'symbol-tdl': '02', 'symbol-tpc': '03', 'symbol-tfa': '04', 'symbol-tcu': '05', 'symbol-tde': '06',
         'symbol-tic': '07', 'symbol-eoep': '08', 'symbol-tskp': '09', 'symbol-fhvp': '10', 'symbol-tdcp': '11', 'symbol-rcore': '50',
         'symbol-rtdl': '51', 'symbol-rtpc': '52', 'symbol-rtfa': '53', 'symbol-rtcu': '54', 'symbol-par': '90', 'sym2-core26': '12'}
_SYMB = {'symbol-nc': 60100, 'symbol-hw': 60200, 'symbol-wh': 60300, 'symbol-jf': 60400, 'symbol-sc': 60500, 'sym2-tommy': 60150,
         'sym2-carolyn': 60250, 'sym2-andre': 60350, 'sym2-marie': 60450, 'sym2-miguel': 60550, 'symbol-tbaee': 89000}
_hubtxt = []  # 편집기 미리보기는 허브 탭 항목 전부를 보이므로 그 본문 속 카드도 넣음
for _f in ('hub_c1_faq.json', 'hub_c1_notes.json'):
    _pf = os.path.join(SITE, 'json', _f)
    if os.path.exists(_pf): _hubtxt.append(open(_pf, encoding='utf-8').read())
for i in list(items) + _hubtxt:
    for _cls, _num in re.findall(r'class=\\?"([a-z0-9_\-]+)\\?"></span> (\d+)', i if isinstance(i, str) else json.dumps(i, ensure_ascii=False)):
        _code = (_SYMP[_cls] + _num.zfill(3)) if _cls in _SYMP else (str(_SYMB[_cls] + int(_num)) if _cls in _SYMB else '')
        if _code in cards: used.add(_code)
        elif _code + 'a' in cards: used.add(_code + 'a')
        elif _cls in ('symbol-eoec', 'symbol-tskc', 'symbol-fhvc', 'symbol-tdcc') and _num.isdigit():  # 캠페인 확장: 인쇄 번호 + 500
            _c = {'symbol-eoec': '08', 'symbol-tskc': '09', 'symbol-fhvc': '10', 'symbol-tdcc': '11'}[_cls] + str(int(_num) + 500)
            used |= {c for c in (_c, _c + 'a') if c in cards}
        elif _cls.startswith('symbol-'):  # 그 밖: 팩 코드와 번호로
            used |= {c for c, v in cards.items() if v.get('pack_code') == _cls[7:] and c[2:].lstrip('0') == _num}
out_cards = {}
for code in used:
    c = cards.get(code) or cards.get(re.sub(r'[ab]$', '', code))
    if not c: continue
    enc = bool(c.get('encounter_code'))
    d = {'n': c.get('name'), 'ko': bool(c.get('_ko')), 't': c.get('type_code'), 'tr': c.get('traits', ''),
         'f': c.get('faction_code'), 'p': c.get('pack_code')}
    if c.get('subname'): d['sub'] = c['subname']
    if enc:
        d['e'] = c['encounter_code']
        # 조우 카드 문구는 영문 원문만(사용자 12/07: 왼쪽 칸에 영문 출력 허용). 한글 문구는 넣지 않음
        if c.get('type_code') == 'scenario':
            # 시나리오 참조 카드는 한국어 앞뒷면 문구 게시 가능(저작권 예외)
            d['x'] = c.get('text', ''); d['xb'] = c.get('back_text', '')
        elif c.get('_text_en'): d['xe'] = c['_text_en']
        # 조우 카드 문구 한국어(허브 룰링 모음 전용, 룰링 편집기가 scenario_faq_ko.json의 'card:<코드>'에 저장)
        _ck = (ko_tr.get('card:' + code) or {}).get('x', '').strip()
        if _ck and c.get('type_code') != 'scenario': d['xk'] = _ck
        if c.get('type_code') != 'scenario' and c.get('_flavor_en'): d['fl'] = c['_flavor_en']
        if c.get('_name_en') and c['_name_en'] != d['n']: d['ne'] = c['_name_en']
    else:
        d['x'] = c.get('text', '')
        if c.get('xp'): d['xp'] = c['xp']
        if c.get('flavor'): d['fl'] = c['flavor']
    # 룰링 편집기에서 고친 카드 이름, 특성, 문구(모든 카드, KO['card:<코드>']). 원래 값은 o에 남겨 편집기가 고친 것인지 가림
    _co = ko_tr.get('card:' + code) or {}
    for _f in ('n', 'tr', 'x', 'xb'):
        if _f not in _co or (_f == 'x' and enc and c.get('type_code') != 'scenario'): continue
        if _f == 'xb' and c.get('type_code') != 'scenario': continue
        if _co[_f] != d.get(_f, ''): d.setdefault('o', {})[_f] = d.get(_f, ''); d[_f] = _co[_f]
    out_cards[code] = d

out_scen = {}
for code, s in scen.items():
    out_scen[code] = {'en': s['name'], 'ko': PRINT_KO.get(code) or scen_ko.get(code),
                      'print': code in PRINT_KO, 'camp': camp_of.get(code, s.get('campaign_code')),
                      'loc': s.get('campaign_guide_location'), 'sets': [e['code'] for e in s['encounter_sets']]}
out_camps = [{'code': c['code'], 'en': c['name'], 'ko': PRINT_KO.get(c['code']) or camp_ko.get(c['code']),
              'print': c['code'] in PRINT_KO, 'guide': c.get('campaign_guide_url'), 'scen': c['scenarios']}
             for c in camps]
used_sets = {e for s in scen.values() for e in s['encounter_sets'] for e in [e['code']]}
out_sets = {e: {'en': enc_en.get(e, e), 'ko': enc_ko.get(e), 'n': len(set_users.get(e, []))} for e in used_sets}

types_ko = {t['code']: t['name'] for t in J(f'{ADB}/translations/ko/types.json')}
# 시나리오 참조 카드(전문 게시 허용): 시나리오 자기 세트의 type=scenario 카드, 한글 번역 있는 것만
for code, s in scen.items():
    own = s['encounter_sets'][0]['code'] if s['encounter_sets'] else None
    ref = [c for c in cards.values() if c.get('encounter_code') == own and c.get('type_code') == 'scenario' and c.get('_ko')]
    if ref and re.search('[가-힣]', ref[0].get('text', '') or ''):
        c = sorted(ref, key=lambda c: c['code'])[0]
        out_scen[code]['ref'] = {'code': c['code'], 'n': c['name'], 'x': c.get('text', ''), 'b': c.get('back_text', '')}
        # 메타 자료에 한글 시나리오명이 없으면(영문 그대로, 예: 수몰된 도시) 시나리오 참조 카드의 한글 이름으로(12/19 사용자 지적)
        _o = out_scen[code]
        if (not _o['ko'] or _o['ko'] == _o['en']) and re.search('[가-힣]', c['name']): _o['ko'] = c['name']
packs = {p['code']: p for p in J(f'{ADB}/packs.json')}
packs_ko = {p['code']: p['name'].replace('햄록', '헴록') for p in J(f'{ADB}/translations/ko/packs.json')}  # 표기 ‘헴록’(사용자 12/20)
CYC_KO = {'core': '기본판', 'dwl': '던위치의 유산', 'ptc': '카르코사로 가는 길', 'tfa': '잊힌 시대', 'tcu': '끝맺지 못한 의식',
          'tde': '꿈을 먹는 자', 'tic': '인스머스에 드리운 음모', 'eoe': '지구의 끝자락', 'tsk': '진홍색 열쇠',
          'fhv': '헴록 베일의 축일', 'tdc': '수몰된 도시', 'core_ch2': '기본판 (2026)'}  # 허브 제품 기호 표기
CYC2CAMP = {'core': 'core', 'dwl': 'dwl', 'ptc': 'ptc', 'tfa': 'tfa', 'tcu': 'tcu', 'tde': 'tde_a', 'tic': 'tic', 'eoe': 'eoe',
            'tsk': 'tsk', 'fhv': 'fhv', 'tdc': 'tdc', 'core_ch2': 'core_ch2', 'parallel': 'parallel', 'side_stories': 'side_stories',
            'investigator': 'investigator', 'investigator_decks_ch2': 'investigator_decks_ch2', 'promotional': 'promotional',
            'scenario_packs_ch2': 'scenario_packs_ch2'}
products = {}   # 캠페인 코드 → {packs: [[pack 한글명, [카드…]], …]}
for i in items:
    for code in i['pcards']:
        c = cards.get(code) or cards.get(re.sub(r'[ab]$', '', code))
        pk = packs.get(c['pack_code'], {}); cyc = pk.get('cycle_code', '')
        camp = c['pack_code'] if cyc == 'return' else CYC2CAMP.get(cyc)
        if not camp: continue
        g = products.setdefault(camp, {})
        label = CYC_KO.get(cyc) if cyc in CYC_KO else (packs_ko.get(c['pack_code']) or pk.get('name'))
        lst = g.setdefault(label, [])
        if code not in lst: lst.append(code)
products = {k: [[lab, sorted(v)] for lab, v in g.items()] for k, g in products.items()}
# 룰링 편집기의 카드 검색용 전체 목록: {번호: [한국어 이름, 영문 이름, 종류, 진영, 팩, 조우 세트, 부제, 레벨]}
_idx = {}
for code, c in sorted(cards.items()):
    if c.get('hidden') and not c.get('encounter_code'): continue
    o = cards.get(c.get('duplicate_of') or '') or {}  # 챕터 2 재수록 카드는 원본에서 빈 칸을 채움
    g = lambda k: c.get(k) if c.get(k) not in (None, '') else o.get(k)
    _idx[code] = [c.get('name', '') if c.get('_ko') else (o.get('name', '') if o.get('_ko') else ''), g('_name_en') or '', g('type_code') or '', g('faction_code') or '', c.get('pack_code', ''), c.get('encounter_code', ''), (c.get('subname') if c.get('_ko') or not o else o.get('subname')) or '', g('xp')]
json.dump(_idx, open(os.path.join(os.path.dirname(OUT) or '.', 'card_index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
# 룰링 편집기의 ‘링크 넣기’ 검색용 허브 항목 목록: {앵커 id: [제목, 챕터, 하위 탭]} (chapters.html의 본문 칸에서)
_anc = {}
_ch = os.path.join(SITE, 'chapters.html')
if os.path.exists(_ch):
    _cur = None
    for _ln in open(_ch, encoding='utf-8'):
        _m = re.search(r'class="content-panel[^"]*" data-sub="([a-z]+)" data-ch="(c[12])"', _ln)
        if _m: _cur = (_m.group(2), _m.group(1))
        elif 'class="content-panel' in _ln: _cur = None
        if not _cur: continue
        for _m in re.finditer(r' id="([A-Za-z0-9_\-]+)"[^>]*>(?:\s*<[^>]+>)*?\s*<h[23] class="(?:block-title|subsec-title)">(.*?)</h[23]>', _ln):
            _t = html.unescape(re.sub(r'<[^>]+>', '', _m.group(2))).strip()
            if _t: _anc[_m.group(1)] = [_t, _cur[0], _cur[1]]
json.dump(_anc, open(os.path.join(os.path.dirname(OUT) or '.', 'hub_anchors.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
# 분류 바꾸기(룰링 편집기, KO[id].okind, 자유 분류): 보통 흐름은 커뮤니티 룰링(이메일, 디스코드) → ArkhamDB 룰링 → 공식 FAQ, 규칙 명확화.
# okind: email, discord(→ kind mail), adb, faq, notes(규칙 보충 해설). 원래 종류는 kind0(편집기용).
# odate: 답변 날짜(email/discord/adb, 없으면 영문 끝 ‘(Rules Forum Answer, June 2024)’ 표기나 원래 날짜) 또는 출처 표기(faq/notes, 예: v2.4)
_MON = {m: n for n, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'], 1)}
def _adate(t):
    m = None
    for m in re.finditer(r'\(([^()]*?)\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})\)', t or ''): pass
    return f"{m.group(3)}/{_MON[m.group(2).lower()]:02d}" if m else ''
_STG0 = {'adb': 'adb', 'mail': 'email', 'faq': 'faq', 'cafe': 'faq'}
# json/cafe_origin.json: {구 허브 FAQ(json/faq.json) 항목 id: [실제 출처 분류, 근거]} (2026/12/10 문맥 대조, 사용자: 구 허브 FAQ는
# 공식 FAQ, 번역 때 디자이너 질의응답, ArkhamDB, 공식 규칙 명확화가 섞인 묶음이라 항목마다 실제 출처로 분류). 분류: adb, faq, notes, designer, ''(확인 전)
# 편집기 분류(KO[id].okind)가 있으면 그것이 우선
_corig = J(f'{SITE}/json/cafe_origin.json') if os.path.exists(f'{SITE}/json/cafe_origin.json') else {}
for it in items:
    if it.pop('_toadb', None): it['kind'] = 'adb'; it.pop('ch', None); continue
    o = ko_tr.get(it['id']) or {}
    ok = o.get('okind')
    if it['kind'] == 'cafe':
        _oc = (_corig.get(it['id']) or ['', ''])[0]
        it['ocls'] = _oc or 'unk'
        if not ok and _oc in ('adb', 'notes', 'designer'): ok = _oc
    if not ok and o.get('odate') and it['kind'] in _STG0: ok = _STG0[it['kind']]  # 원래 분류 그대로 출처 표기(odate)만 바꾼 항목
    if ok not in ('email', 'discord', 'adb', 'faq', 'notes', 'kor', 'korr', 'designer') or it['kind'] not in ('adb', 'mail', 'rules', 'faq', 'general', 'cafe', 'errata'): continue
    if ok == _STG0.get(it['kind']) and not o.get('odate'): continue
    k0 = it['kind']; it['kind0'] = k0
    d = o.get('odate') or ''
    if ok in ('email', 'discord', 'adb'):
        d = d or _adate(it.get('a_en')) or (str(it.get('cite') or '') if k0 in ('mail', 'rules', 'adb') else str(it.get('date') or '') if k0 == 'cafe' else '')
    if k0 == 'cafe':  # 허브 수록 한국어(json/faq.json, 구 허브 카드 FAQ): 한국어 문구를 다른 종류처럼 ko.q/a로 옮김
        it['ko'] = {**(it.get('ko') or {}), 'q': it.get('q_ko') or '', 'a': it.get('a_ko') or '', 'tr': 'reviewed'}
        it['ko'].setdefault('v', 'adopt')  # 허브에 이미 실려 있던 한국어라 판정 없으면 채택(다른 종류로 바뀌어도 공개 화면에 남게)
        it.setdefault('q_en', ''); it.setdefault('a_en', '')
    it['kind'] = 'mail' if ok in ('email', 'discord') else 'kor' if ok in ('korr', 'designer') else ok
    if it['kind'] == 'kor': it['sub'] = {'designer': '디자이너', 'korr': '룰링'}.get(ok, '정오')
    it.pop('ch', None)
    if ok == 'discord': it['ch'] = 'discord'
    if ok in ('notes', 'kor', 'korr', 'designer'):
        it['cite'] = ('번역 시 디자이너 질의응답' + (f' ({d})' if d else '')) if ok == 'designer' else d or '한국어판 룰링' if ok == 'korr' else (d or '한국어판 정오') if ok == 'kor' else '규칙 보충 해설' + (f' ({d})' if d else '')
        it['q_ko'] = o.get('q') or it.get('q_ko') or ''; it['a_ko'] = o.get('a') or it.get('a_ko') or ''
    else:
        it['cite'] = d
# 같은 판정으로 이은 항목의 출처를 이은 곳에 ‘같은 판정’ 줄로 남김(사용자 12/17: 합치지 않고 이음, 카드 페이지엔 높은 출처 하나 + 같은 판정 한 줄)
_LK = {L['id']: L['to'] for L in LINKED}
_ITM = {i['id']: i for i in items}
def _final(t, n=0):
    for c in (t, 'hub:' + t, 'hub:' + t.split('#')[0]):
        if c in _ITM: return _ITM[c]
    return _final(_LK[t], n + 1) if t in _LK and n < 9 else None
_SL = {'general': 'FFG 일반 FAQ', 'faq': 'FFG FAQ', 'errata': 'FFG 캠페인 정오', 'rules': 'FFG 규칙 문의 답변', 'mail': '커뮤니티 룰링', 'adb': 'ArkhamDB 룰링', 'notes': '규칙 보충 해설'}
for L in LINKED:
    T = _final(L['to'])
    if not T: continue
    _o = ko_tr.get(L['id']) or {}
    if (_o.get('v') or '') in ('reject', 'na') or _o.get('del'): continue
    k = L['kind']
    lab = ('구 허브 FAQ' if L.get('ocls') == 'unk' else '공식 FAQ 한국어판') if k == 'cafe' else L.get('cite') or '한국어판 룰링' if k == 'kor' else _SL.get(k, k)
    if k in ('mail', 'adb', 'rules') and L.get('cite'): lab += f" ({str(L['cite']).replace('-', '/')})"
    elif k in ('general', 'faq') and L.get('cite'): lab += ' ' + re.sub(r'^faq-', '', str(L['cite']))
    if lab not in T.setdefault('samel', []): T['samel'].append(lab)
json.dump({'built': __import__('datetime').date.today().isoformat(), 'camps': out_camps, 'scen': out_scen,
           'sets': out_sets, 'products': products, 'types': types_ko, 'cards': out_cards, 'items': items, 'linked': LINKED, 'removed': REMOVED,
           'img': sorted(f[:-4] for f in os.listdir(os.path.join(SITE, "cards")) if f.endswith('.png')) if os.path.isdir(os.path.join(SITE, "cards")) else []},
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
import collections
print(len(items), collections.Counter(i['kind'] for i in items), len(out_cards), os.path.getsize(OUT))
