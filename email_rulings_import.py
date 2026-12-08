#!/usr/bin/env python3
"""디스코드 등에서 모은 FFG 규칙팀 이메일 답변을 룰링 모음용 json/email_rulings.json으로 바꿈.

사용: python3 email_rulings_import.py <수집본 email_rulings.json> <arkhamdb-json-data 폴더> json/email_rulings.json
- 수집본 항목: {id, date, cards:[영문 카드명], summary_ko, original, on_arkhamdb, links, note}
- 영문 카드명 → 카드 번호: 답변 날짜보다 먼저 나온 카드만(챕터 2 재판 등 제외), 재판본(duplicate_of) 제외,
  같은 이름이 여럿이면 모두(레벨별 사본 등)
- 출력 항목: {id:'mail-…', date, cards, text(영문 원문, 편집기 번역용), sum(수집 요약, 참고용), adb, links, note}
  허브에는 편집기에서 한국어 번역(scenario_faq_ko.json)을 넣은 항목만 보임
"""
import json, os, re, sys, glob

src, adb, out = sys.argv[1:4]
J = lambda p: json.load(open(p, encoding='utf-8'))
packs = {p['code']: p.get('date_release') or '9999' for p in J(f'{adb}/packs.json')}
byname = {}
for f in glob.glob(f'{adb}/pack/**/*.json', recursive=True):
    for c in J(f):
        if c.get('duplicate_of_code') or not c.get('name'): continue
        byname.setdefault(c['name'].strip().lower(), []).append((c['code'], packs.get(c.get('pack_code'), '9999')))

ALIAS = {'suzi': 'subject 5u-21', 'monroe': 'sergeant monroe'}  # 수집본의 별칭 → 카드 이름
def norm(n):
    n = re.sub(r'[^0-9a-z]', '', n.lower())
    return n
byname = {norm(k): v for k, v in byname.items()}

res, miss = [], set()
for r in J(src)['rulings']:
    codes = []
    for n in r.get('cards', []):
        hits = byname.get(norm(ALIAS.get(n.lower(), n))) or byname.get(norm(re.sub(r'\s*\(.*?\)\s*$', '', n)))
        if not hits: miss.add(n); continue
        for code, d in hits:
            if d <= r['date'] and code not in codes: codes.append(code)
    res.append({'id': 'mail-' + re.sub(r'[^0-9A-Za-z]', '', r['id']), 'date': r['date'], 'cards': codes,
                'text': r.get('original', ''), 'sum': r.get('summary_ko', ''), 'adb': bool(r.get('on_arkhamdb')),
                'links': r.get('links', []), 'note': r.get('note', '')})
json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(res), '건,', sum(1 for x in res if x['cards']), '건 카드 연결', '| 못 찾은 이름:', sorted(miss)[:40])
