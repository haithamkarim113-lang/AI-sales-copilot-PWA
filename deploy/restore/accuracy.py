"""Render audited numerical answers only after the private workflow approves the snapshot."""
import datetime, hashlib, json, re
from pathlib import Path
from acceptance import summary

def tables(root):
    raw=(root/'approved.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='fda8d653a06c894f95c4468f23324e52f44c45cb33c36411bccaf0ddca4fb88a':
        raise ValueError('unapproved dataset')
    source=(Path(__file__).resolve().parents[2]/'index.html').read_text()
    questions=re.findall(r"""sendQuick\('([^']+)'\)""",source)
    data=summary(json.loads(raw))
    result={}
    overdue=data['open_over_24h']
    uncertain=data['uncertain_24h']
    lines=[f"حتى {data['as_of']}، تجاوزت {len(overdue)} صفقة مفتوحة 24 ساعة دون متابعة مؤكدة."]
    if uncertain:
        lines.append('تواصل أمس غير محسوم لغياب ساعة الاتصال: '+ '، '.join(uncertain))
    lines.extend(r[0]+' — '+r[1]+' — '+r[6] for r in data['leads'] if r[0] in overdue)
    result[questions[2]]='\n'.join(lines)
    result[questions[0]]='لا يحدد الجدول مواعيد استحقاق. استخدمت انقطاع المتابعة مؤشراً للتأخر.\n'+result[questions[2]]
    def totals(pair):
        return f'{pair[0]} صفقة بقيمة {pair[1]:,} جنيه'
    stages=['جديد','مؤهل','عرض سعر مرسل','تفاوض','متابعة','مغلق بنجاح','مغلق بخسارة']
    lines=['المفتوح: '+totals(data['open_pipeline']), 'الإجمالي مع المغلق: '+totals(data['all'])]
    lines.extend(name+' — '+totals(pair) for name,pair in zip(stages,data['by_stage'].values()))
    result[questions[1]]='\n'.join(lines)
    reps=data['reps']
    lines=[]
    for rep in sorted(reps):
        counts=reps[rep]
        lines.extend([rep,'الإجمالي: '+totals(counts['all']),'المفتوح: '+totals(counts['open']),'الفوز: '+totals(counts['won']),''])
    for field,label in [('all','إجمالي الصفقات'),('open','الصفقات المفتوحة'),('won','الصفقات الرابحة')]:
        leader=max(reps,key=lambda k:reps[k][field][1])
        lines.append('الأعلى في قيمة '+label+': '+leader)
    if len(set(r['won'][0] for r in reps.values()))==1:
        lines.append('يتساوى المندوبون في عدد الصفقات الرابحة.')
    result[questions[3]]='\n'.join(lines)
    return result
