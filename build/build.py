import json, re, sys, math
import pandas as pd
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plain import P, ISS, D, LOCK, LAW, REVENUE_LOSS

DD = os.path.join(HERE, '..', 'raw') + os.sep   # downloaded CSVs (not committed)
OUT = os.path.join(HERE, '..') + os.sep
Y = 2025  # InfoBase "2025" = fiscal year 2025-26 (actuals)

s = pd.read_csv(DD+'programs_spending.csv')
f = pd.read_csv(DD+'programs_ftes.csv')
p = pd.read_csv(DD+'programs.csv')
v = pd.read_csv(DD+'programs_voted_spending.csv')
st = pd.read_csv(DD+'programs_statutory_spending.csv')
o = pd.read_csv(DD+'organizations.csv', low_memory=False)
oc = pd.read_csv(DD+'programs_outcomes.csv', low_memory=False)
ind = pd.read_csv(DD+'programs_indicators.csv', low_memory=False)
res = pd.read_csv(DD+'programs_results.csv', low_memory=False)

py = p[p.year == Y]
progs = py[py.type == 'program'][['id', 'name_en', 'parent_id', 'dept_code', 'program_code']]
crs = py[py.type == 'core_responsibility'][['id', 'name_en', 'dept_code', 'program_code']].rename(columns={'id': 'cr_id', 'name_en': 'cr_name', 'program_code': 'cr_code'})

sp = s[s.year == Y][['program_id', 'dept_code', 'program_code', 'expenditure', 'expenditure_planned_1']]
ft = f[f.year == Y][['program_id', 'fte']]
m = sp.merge(progs[['id', 'name_en', 'parent_id']], left_on='program_id', right_on='id', how='left')
m = m.merge(ft, on='program_id', how='left')
m = m.merge(crs[['cr_id', 'cr_name', 'cr_code']], left_on='parent_id', right_on='cr_id', how='left')

# cost mix by standard object
a = pd.concat([v[v.year == Y][['program_id', 'standard_object_id', 'expenditure']],
               st[st.year == Y][['program_id', 'standard_object_id', 'expenditure']]])
piv = a.pivot_table(index='program_id', columns='standard_object_id', values='expenditure', aggfunc='sum').fillna(0)
for c in range(1, 23):
    if float(c) not in piv.columns: piv[float(c)] = 0.0
GROUPS = {'staff': [1], 'contracts': [4], 'ops': [2, 3, 5, 6, 7], 'capital': [8, 9], 'transfers': [10], 'debt': [11], 'other': [12]}
REV = [20, 21, 22]

# statutory transfers share (payments set by law)
stat_tp = st[(st.year == Y) & (st.standard_object_id.isin([10, 12]))].groupby('program_id').expenditure.sum()

# organizations
org = o.sort_values('year').groupby('dept_code').tail(1).set_index('dept_code')

def title(dc):
    if dc in org.index:
        r = org.loc[dc]
        t = r.applied_title_en if isinstance(r.applied_title_en, str) else r.legal_title_en
        return t
    return dc

def clean(t):
    if not isinstance(t, str): return ''
    t = re.sub(r'<[^>]+>', ' ', t); t = re.sub(r'\s+', ' ', t).strip()
    return t

def first_sentences(t, n=260):
    t = clean(t)
    if len(t) <= n: return t
    cut = t[:n]
    k = cut.rfind('. ')
    return (cut[:k+1] if k > 80 else cut.rstrip() + '…')

# outcomes (stated goals) per core responsibility
ocy = oc[(oc.year == Y) & (oc.program_type == 'core_responsibility')]
goals = ocy.groupby(['dept_code', 'program_code']).name_en.apply(lambda x: [clean(t) for t in x][:3]).to_dict()

# indicators with 2025-26 actuals
iy = ind[(ind.year == Y)][['id', 'program_type', 'program_code', 'dept_code', 'name_en', 'datatype']]
ry = res[(res.year == Y)][['indicator_id', 'program_code', 'dept_code', 'actual_result_value', 'actual_result_text_en', 'actual_result_status',
                          'planned_result_min_value', 'planned_result_max_value', 'planned_result_text_en']]
ir = iy.merge(ry, left_on=['id', 'program_code', 'dept_code'], right_on=['indicator_id', 'program_code', 'dept_code'], how='inner').drop_duplicates(['dept_code', 'program_code', 'name_en'])
SERVICE = re.compile(r'(?:within|service standard|days|wait|processed|backlog|satisf|answered|calls|on time|minutes|issued)', re.I)

def fmtnum(x, dt):
    if x is None or (isinstance(x, float) and math.isnan(x)): return None
    dt = str(dt)
    if dt == 'percent':
        return f"{x:g}%"
    if dt == 'dollar':
        return f"${x/1e9:.3g} billion" if abs(x) >= 1e9 else (f"${x/1e6:.3g} million" if abs(x) >= 1e6 else f"${x:,.0f}")
    if abs(x) >= 1e6: return f"{x/1e6:.3g} million"
    if abs(x) >= 1000: return f"{x:,.0f}"
    return f"{x:g}"

def indicators(dc, crcode):
    x = ir[(ir.dept_code == dc) & (ir.program_code == crcode)].copy()
    if x.empty: return []
    x['has_actual'] = x.actual_result_value.notna() | x.actual_result_text_en.notna()
    x['svc'] = x.name_en.fillna('').str.contains(SERVICE)
    x = x.sort_values(['has_actual', 'svc'], ascending=False)
    out = []
    for r in x.head(3).itertuples():
        act = fmtnum(r.actual_result_value, r.datatype) or clean(r.actual_result_text_en)
        tmin, tmax = r.planned_result_min_value, r.planned_result_max_value
        if isinstance(r.planned_result_text_en, str) and r.planned_result_text_en.strip():
            tgt = clean(r.planned_result_text_en)
        elif not (isinstance(tmin, float) and math.isnan(tmin)):
            tgt = fmtnum(tmin, r.datatype)
            if not (isinstance(tmax, float) and math.isnan(tmax)): tgt = f"{tgt} to {fmtnum(tmax, r.datatype)}"
        else:
            tgt = ''
        out.append({'n': clean(r.name_en)[:220], 'a': (act or '')[:120], 't': (tgt or '')[:120],
                    'ok': None if pd.isna(r.actual_result_status) else str(r.actual_result_status)})
    return out

depts = {}
for r in m.itertuples():
    net = r.expenditure if not pd.isna(r.expenditure) else 0.0
    if net < 1e6: continue  # skip lines under $1M net
    dc = r.dept_code; key = f"{dc}:{r.program_code}"
    row = piv.loc[r.program_id] if r.program_id in piv.index else None
    mix = {}
    if row is not None:
        for g, ids in GROUPS.items():
            mix[g] = max(0.0, float(sum(row[float(i)] for i in ids)))
        rev = float(sum(row[float(i)] for i in REV))
    else:
        rev = 0.0
    gross = sum(mix.values())
    if gross <= 0:
        mix = {'other': net}; gross = net
    fr = {g: round(val / gross, 4) for g, val in mix.items() if val / gross >= 0.0005}
    is_iss = r.program_code.startswith('ISS')
    name = r.name_en if isinstance(r.name_en, str) else r.program_code
    d = P.get(key) or (ISS.get(r.program_code[:5]) if is_iss else None) or ''
    item = {'k': key, 'n': name, 's': round(net / 1e6, 1), 'f': round(float(r.fte), 1) if not pd.isna(r.fte) else None, 'mx': fr}
    if d: item['d'] = d
    if is_iss: item['iss'] = r.program_code[:5] if r.program_code[:5] in ISS else 'ISS00'
    if key in LOCK: item['lock'] = LOCK[key]
    if key in LAW and key not in LOCK: item['law'] = 1
    if key in REVENUE_LOSS: item['rl'] = 1
    stp = float(stat_tp.get(r.program_id, 0.0))
    if stp / max(net, 1) > 0.5 and key not in LOCK: item['law'] = 1
    if fr.get('debt', 0) > 0.5 and key not in LOCK: item['lock'] = 'Interest on debt is owed to lenders.'
    if dc not in depts:
        od = org.loc[dc] if dc in org.index else None
        depts[dc] = {'c': dc, 'n': title(dc), 'd': D.get(dc) or first_sentences(od.description_en if od is not None else ''), 'crs': {}}
    crn = r.cr_name if isinstance(r.cr_name, str) else 'Other'
    crc = r.cr_code if isinstance(r.cr_code, str) else ''
    if is_iss: crn, crc = 'Internal Services', 'ISS00'
    cr = depts[dc]['crs'].setdefault(crn, {'n': crn, 'c': crc, 'ps': []})
    cr['ps'].append(item)

out = []
for dc, d in depts.items():
    crl = []
    for crn, cr in d['crs'].items():
        cr['ps'].sort(key=lambda x: -x['s'])
        if cr['c'] and cr['c'] != 'ISS00':
            g = goals.get((dc, cr['c']))
            if g: cr['g'] = g
            ii = indicators(dc, cr['c'])
            if ii: cr['ind'] = ii
        crl.append(cr)
    crl.sort(key=lambda c: (c['n'] == 'Internal Services', -sum(p['s'] for p in c['ps'])))
    d['crs'] = crl
    d['s'] = round(sum(p['s'] for c in crl for p in c['ps']), 1)
    d['f'] = round(sum((p['f'] or 0) for c in crl for p in c['ps']), 1)
    out.append(d)
out.sort(key=lambda d: -d['s'])
# Two large benefits paid outside departmental appropriations (source: Annual Financial Report 2025-26, Table 5)
out.append({'c': 'AFR', 'n': 'Benefits paid outside department budgets', 'x': 1,
  'd': 'Two big benefits that do not appear in departmental spending data. Figures from the 2025-26 Annual Financial Report. Their delivery staff are counted under CRA and ESDC.',
  's': 58930.0, 'f': 0, 'crs': [{'n': 'Benefits to people', 'c': '', 'ps': [
    {'k': 'AFR:CCB', 'n': "Children's benefits (Canada Child Benefit)", 's': 30100.0, 'f': None, 'mx': {'transfers': 1.0}, 'lock': LOCK['AFR:CCB'],
     'd': 'Tax-free monthly payment to families with children under 18, larger for lower incomes. Paid through the tax system.'},
    {'k': 'AFR:EI', 'n': 'Employment Insurance benefits and support measures', 's': 28830.0, 'f': None, 'mx': {'transfers': 1.0}, 'lock': LOCK['AFR:EI'], 'ei': 1,
     'd': 'Payments to people who lose their jobs, are sick, or are on parental leave, plus EI-funded job training.'}]}]})

tot_s = sum(d['s'] for d in out); tot_f = sum(d['f'] for d in out)
# personnel cost per FTE (gov-wide, from the same data)
pers = float(piv[1.0].sum()) / 1e6
meta = {'year': '2025-26', 'total_spend_m': round(tot_s, 1), 'total_fte': round(tot_f), 'personnel_m': round(pers, 1),
        'n_depts': len(out), 'n_programs': sum(len(c['ps']) for d in out for c in d['crs'])}
import os
os.makedirs(OUT, exist_ok=True)
json.dump({'meta': meta, 'depts': out}, open(OUT + 'data.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print(meta, os.path.getsize(OUT + 'data.json'))
