"""Arabic answers for a single authorized snapshot. No cross-request state."""
import datetime
import json
import re
import unicodedata
from collections import defaultdict

QUESTIONS = (
    "ما هي الصفقات المتأخرة حالياً؟",
    "اعطني ملخص البايبلاين وقيمة الصفقات",
    "من العملاء الذين تجاوزوا 24 ساعة بدون متابعة؟",
    "قيّم أداء فريق المبيعات بناءً على البيانات",
    "اكتب مسودة رسالة متابعة لأهم صفقة مفتوحة",
)
STAGES = dict(zip(("New", "Qualified", "Proposal Sent", "Negotiation", "Follow Up",
                   "Closed Won", "Closed Lost"),
                  ("جديد", "مؤهل", "عرض سعر مرسل", "تفاوض", "متابعة", "مغلق بنجاح", "مغلق بخسارة")))


def amount(row):
    return int(str(row[7]).replace(",", ""))


def opened(row):
    return row[6] not in ("Closed Won", "Closed Lost")


def totals(rows):
    return len(rows), sum(map(amount, rows))


def display(rows):
    count, value = totals(rows)
    return f"{count} صفقة بقيمة {value:,} جنيه"


def follow_up(active, today):
    ages = [(r, (today - datetime.date.fromisoformat(r[9])).days) for r in active]
    overdue = sorted((r for r, age in ages if age >= 2), key=lambda r: r[9])
    uncertain = [r for r, age in ages if age == 1]
    lines = [f"حتى {today} بتوقيت UTC، تجاوزت {len(overdue)} صفقة مفتوحة 24 ساعة دون متابعة مؤكدة."]
    if uncertain:
        lines.append(f"تواصل أمس غير محسوم لغياب ساعة الاتصال ({len(uncertain)} صفقة).")
    lines.extend(f"{r[0]} — {r[1]} — {r[9]}" for r in overdue[:10])
    if len(overdue) > 10:
        lines.append("عُرضت أقدم 10 صفقات فقط.")
    return "\n".join(lines)


def team_report(reps):
    scores = {}
    for rep, items in reps.items():
        scores[rep] = (items, list(filter(opened, items)), [r for r in items if r[6] == "Closed Won"])
    lines = []
    for i, label in enumerate(("إجمالي الصفقات", "الصفقات المفتوحة", "الصفقات الرابحة")):
        values = {rep: totals(group[i])[1] for rep, group in scores.items() if group[i]}
        if values:
            peak = max(values.values())
            best = [rep for rep, value in values.items() if value == peak]
            lines.append(f"الأعلى في قيمة {label}: " + "، ".join(best[:3]) + (" وآخرون" if len(best)>3 else ""))
    for rep in sorted(scores, key=lambda x: -totals(scores[x][0])[1])[:6]:
        all_deals, current, won = scores[rep]
        lines.append(f"{rep}\nالإجمالي: {display(all_deals)}\nالمفتوح: {display(current)}\nالفوز: {display(won)}")
    if len(scores) > 6:
        lines.append("عُرضت تفاصيل أعلى 6 مندوبين بالقيمة الإجمالية فقط.")
    return "\n".join(lines)


def draft(active):
    if not active:
        return "لا توجد صفقات مفتوحة للمتابعة."
    r = max(active, key=amount)
    return (f"مسودة متابعة لأعلى صفقة مفتوحة بالقيمة ({r[0]})\n"
            f"مرحباً {r[1]}،\nأود متابعة عرضنا لشركة {r[2]} بقيمة {amount(r):,} جنيه. "
            "هل لديكم أي استفسارات حول العرض؟ ومتى يناسبكم اتصال قصير لمناقشة الخطوة التالية؟\n"
            f"مع تحياتي،\n{r[8]}")


def minimize(message, rows):
    # Mask known customer and staff identifiers and common pasted contact details.
    words = {str(r[i]).strip() for r in rows for i in (0,1,2,3,4,8) if str(r[i]).strip()}
    message = re.sub(r"\S+@\S+|https?://\S+|\+?\d[\d ()-]{6,}\d", "[محذوف]", message)
    folded = message.casefold()
    for word in sorted(words, key=len, reverse=True):
        if word.casefold() in folded:
            message = re.sub(re.escape(word), "[محذوف]", message, flags=re.I)
    return message[:500]


def answer(rows, message, provider):
    items = rows[1:]
    if not items:
        return "لا تتوفر بيانات مبيعات بعد. يرجى رفع ملف الصفقات أولاً."
    text = message.strip()
    active = list(filter(opened, items))
    by_stage, reps = defaultdict(list), defaultdict(list)
    for row in items:
        by_stage[row[6]].append(row)
        reps[row[8]].append(row)
    if text in (QUESTIONS[0], QUESTIONS[2]) or re.search(r"متأخر|متاخر|بدون متابعة|24 ساعة", text):
        prefix = "" if text == QUESTIONS[2] else "لا يحدد الجدول مواعيد استحقاق. استخدمت انقطاع المتابعة مؤشراً للتأخر.\n"
        return prefix + follow_up(active, datetime.datetime.now(datetime.timezone.utc).date())
    if text == QUESTIONS[4] or re.search("مسودة|رسالة متابعة", text):
        return draft(active)
    if text == QUESTIONS[3] or re.search("أفضل مندوب|افضل مندوب|أداء الفريق", text):
        return team_report(reps)
    lines = ["المفتوح: "+display(active), "الإجمالي مع المغلق: "+display(items)]
    lines.extend(label+" — "+display(by_stage[k]) for k,label in STAGES.items() if by_stage[k])
    report = "\n".join(lines)
    if text == QUESTIONS[1] or re.search(r"كم عدد (?:كل |جميع )?الصفقات (?:بما فيها المغلقة|المفتوحة)[؟?]?$", text):
        return report
    # Resolve customer, staff and stage references locally. Whole-token matching
    # distinguishes similarly named accounts (e.g. Team 1 and Team 10).
    folded = text.casefold()
    def mentions(names):
        candidates = [name for name in names if name and name.casefold() in folded]
        return {name for name in candidates if re.search(
            r"(?<![\w-])"+re.escape(name)+r"(?![\w-])", text, re.I)}
    references = mentions({field for r in items for field in r[:3] if len(field)>=3 or field==text})
    people = mentions(reps)
    aliases = {label: stage for stage,label in STAGES.items()}
    aliases.update({stage:stage for stage in STAGES})
    aliases.update({"الجديدة":"New","جديدة":"New","المؤهلة":"Qualified","مؤهلة":"Qualified",
                    "المتابعة":"Follow Up","التفاوض":"Negotiation","الرابحة":"Closed Won",
                    "رابحة":"Closed Won","المغلقة بنجاح":"Closed Won","الخاسرة":"Closed Lost",
                    "خاسرة":"Closed Lost","المغلقة بخسارة":"Closed Lost","مرحلة التفاوض":"Negotiation"})
    stages = {aliases[name] for name in mentions(aliases)}
    if references or people or stages:
        matches = [r for r in items if (not references or references.intersection(r[:3]))
                   and (not people or r[8] in people) and (not stages or r[6] in stages)]
        if "المفتوحة" in text:
            matches = list(filter(opened, matches))
        if not matches:
            return "لا توجد صفقات مطابقة في بياناتك."
        if people and not references and not stages:
            return team_report({person:[r for r in matches if r[8]==person] for person in people})
        return display(matches)+"\n" + "\n".join(
            f"{r[0]} — {r[1]} — {STAGES[r[6]]} — {amount(r):,} جنيه" for r in matches[:10])
    summary = {"all": totals(items), "open_pipeline": totals(active),
               "by_stage": {k: totals(by_stage[k]) for k in STAGES if by_stage[k]}}
    prompt = ("أجب فقط عن سؤال المبيعات التالي باستخدام إحصاءات الحساب المرفقة. "
              "لا تخترع أسماء أو تفاصيل ولا تكتب مسودة. إن لم تكف البيانات فاذكر ذلك.\n"
              + json.dumps({"question": minimize(text, items), "statistics": summary}, ensure_ascii=False))
    try:
        status, result = provider(prompt)
        if status == 200 and isinstance(result.get("output"), str):
            out = ''.join(' ' if unicodedata.category(c)=='Zs' else c for c in result["output"]
                          if c.isprintable() or c=='\n' or unicodedata.category(c)=='Zs').strip()
            if out:
                return out[:1200]
    except (OSError,ValueError,TypeError,AttributeError):
        pass
    return "تعذر تحليل السؤال الآن. إليك ملخص بياناتك المتاح محلياً.\n"+report
