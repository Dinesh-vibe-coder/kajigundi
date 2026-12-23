"""Transparent scoring & quality audit of the DK Technos Chincholi MIDC lead dataset."""
import csv, collections, re, json

BASE = 'data/'
def load(name):
    with open(BASE + name, encoding='utf-8-sig', errors='replace') as fh:
        return list(csv.reader(fh))

db = load('DK_Technos_Data-Company Database.csv')
top = load('DK_Technos_Data-Top 10 Potential Clients.csv')[1:]

# Canonical mapping to the 9 product modules in the DK Technos company profile
CANON = [
 ('Smart Production Execution (MES-lite)', r'production|work.order|job.order|job.work|job/service|oee|batch|bmr|ebmr|shift dashboard|yield dashboard|process dashboard'),
 ('Machine Condition / Predictive Maintenance', r'machine condition|predictive maintenance|preventive maintenance|maintenance|vibration|spindle|pm schedule|breakdown|dies\)'),
 ('Energy & Utility Monitoring', r'energy|utility|utilities|kwh|steam|compressed air|hvac|power monitoring|temperature monitoring'),
 ('Smart Shop Floor Inventory / WMS', r'inventory|wms|barcode|bom|stock|warehouse|weighbridge|weighment|cylinder-asset'),
 ('Smart Quality Intelligence', r'quality|\bqc\b|\bqa\b|haccp|inspection|vision|calibration|lab data|coa|defect|test records|test log|safety/'),
 ('Smart Visitor & Gatepass', r'visitor|gatepass|gate pass|tanker'),
 ('Custom ERP / Business Software', r'erp|crm|order.to.dispatch|order/dispatch|order tracking|dispatch|billing|dealer|project/service|simple erp|light erp|order app|dms'),
 ('AI / Analytics MIS Dashboards', r'mis|kpi|analytics dashboard|management dashboard'),
 ('Industrial Automation / IoT Integration', r'plc|scada|automation|sensor retrofit|iot integration'),
 ('Enterprise Brand Store', r'brand store|merchandis'),
]
def modules(text):
    t = text.lower()
    return [name for name, pat in CANON if re.search(pat, t)]

SCALE_PAT = re.compile(r'1000 employees|listed|world.s largest|usfda|who-gmp|gmp|iso \d|26,208|multi.?unit|\bunits?\b|\bplants?\b|two chincholi|5 plots|annual report|BSE|multi.?plant|1000 kw|450 frame', re.I)
ENERGY_SECTORS = re.compile(r'chemical|pharma|api|textil|spinning|terry|knit|oil|dairy|milk|gas|foundry|casting|motors|pumps|rubber|agro|flour|dal mill|solvent|fertilizer', re.I)
MULTI_PAT = re.compile(r'unit|plant|plot|division|\+|\bgroup\b|corporate|ho\b|branch|multi', re.I)

def norm_name(s):
    s = s.lower()
    s = re.sub(r'\(.*?\)', '', s)
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    s = re.sub(r'\b(pvt|ltd|limited|private|industries|industry|company|co|unit|solapur|chincholi|the|and|of)\b', ' ', s)
    return ' '.join(s.split())[:22]

top_by_norm = {norm_name(r[1]): r for r in top}
def match_top(name):
    n = norm_name(name)
    if n in top_by_norm: return top_by_norm[n]
    for k,v in top_by_norm.items():
        if n[:12] == k[:12] and n[:12] != '': return v
    return None

out = []
for r in db[1:]:
    sno, name, industry, products, addr, person, phone, email, website, need, rec, source = r
    mobiles = re.findall(r'(?<!\d)[6-9]\d{9}(?!\d)', phone)
    emails = re.findall(r'[\w.\-+]+@[\w.\-]+\.[a-zA-Z]{2,}', email)
    named = bool(re.search(r'\b(Mr\.|Ms\.|Mrs\.|Dr\.|[A-Z]\.\s*[A-Z])', person))
    phone_ok = bool(mobiles) or len(re.sub(r'\D','',phone)) >= 10
    email_ok = bool(emails) and 'Not publicly' not in email
    mods = modules(rec)
    scale = bool(SCALE_PAT.search(products + ' ' + industry + ' ' + addr))
    energy = bool(ENERGY_SECTORS.search(industry + ' ' + products))
    multi = bool(MULTI_PAT.search(addr + ' ' + products))
    verify_flag = 'verify' in (source + ' ' + email + ' ' + phone).lower()

    # Score (0-100)
    sc_contact = (12 if mobiles else (6 if phone_ok else 0)) + (10 if email_ok else 0) + (8 if named else 0)
    sc_scale = (10 if scale else 0) + (8 if energy else 0) + (7 if multi else 0)
    sc_fit = min(20, 3 * len(mods))
    src_count = len([x for x in re.split(r'\||;', source) if re.search(r'SIA|website|Zauba|MCA|D&B|DISH|Justdial|annual|filings|IndiaMART|ExportersIndia|ClickedIndia|directory|listing|profile', x, re.I)])
    sc_valid = min(15, 5 * max(1, src_count))
    sc_ease = (4 if not multi else 0) + (3 if named else 0) + (3 if mobiles else 0)
    total = sc_contact + sc_scale + sc_fit + sc_valid + sc_ease
    conf = 'High' if (phone_ok and email_ok and named and not verify_flag) else ('Medium' if (phone_ok or email_ok) and not verify_flag else 'Low')
    t = match_top(name)
    out.append(dict(sno=int(sno), name=name, industry=industry, top_rank=(int(t[0]) if t else None),
                    contact=sc_contact, scale=sc_scale, fit=sc_fit, validation=sc_valid, ease=sc_ease,
                    score=total, confidence=conf, modules=len(mods), named=named,
                    mobile=bool(mobiles), phone_ok=phone_ok, email_ok=email_ok, verify_flag=verify_flag))

out.sort(key=lambda x: (-x['score'], x['sno']))
print('=== MODEL TOP 25 vs ORIGINAL TOP 10 ===')
print(f"{'#':>2} {'DB':>3} {'Top10':>5} {'Score':>5} {'Conf':<7} {'M':>1} {'Nam':>3} {'Mob':>3} {'Eml':>3}  Name")
for i,o in enumerate(out[:25],1):
    print(f"{i:>2} {o['sno']:>3} {str(o['top_rank'] or '-'):>5} {o['score']:>5} {o['confidence']:<7} {o['modules']:>1} {str(o['named'])[0]:>3} {str(o['mobile'])[0]:>3} {str(o['email_ok'])[0]:>3}  {o['name'][:55]}")

print('\n=== ORIGINAL TOP 10 SCORES ===')
for o in sorted([x for x in out if x['top_rank']], key=lambda x: x['top_rank']):
    print(f"  rank {o['top_rank']:>2} | score {o['score']:>3} | conf {o['confidence']:<6} | contact {o['contact']:>2} | scale {o['scale']:>2} | fit {o['fit']:>2} | val {o['validation']:>2} | ease {o['ease']:>2} | {o['name'][:50]}")

print('\n=== HIGH-SCORE COMPANIES NOT IN TOP 10 ===')
for o in [x for x in out[:30] if not x['top_rank']][:12]:
    print(f"  DB #{o['sno']:>2} | score {o['score']:>3} | conf {o['confidence']:<6} | {o['name'][:52]} | {o['industry'][:45]}")

print('\n=== CONFIDENCE & CONTACTABILITY SUMMARY ===')
print('Confidence:', collections.Counter(o['confidence'] for o in out))
print('Named decision maker:', sum(o['named'] for o in out), '/', len(out))
print('Mobile available:', sum(o['mobile'] for o in out), '/', len(out))
print('Usable phone:', sum(o['phone_ok'] for o in out), '/', len(out))
print('Usable email:', sum(o['email_ok'] for o in out), '/', len(out))
print('Verify flag in source/contact:', sum(o['verify_flag'] for o in out), '/', len(out))
print('All three (named + mobile + email):', sum(o['named'] and o['mobile'] and o['email_ok'] for o in out))

with open('analysis/scored_leads.csv','w',newline='',encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
    w.writeheader(); w.writerows(out)
