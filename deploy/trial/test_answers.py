import unittest
from answers import answer, QUESTIONS

def row(name, stage, value):
    return [name+'-id',name,'Company'+name,'0123456789','mail@test.invalid','Referral',stage,str(value),'Seller', '2020-01-01','next','secret text']

class TrialAnswers(unittest.TestCase):
    def test_isolation(self):
        for name,value in [('Alice',42000),('Bob',37000)]:
            data=[[],row(name,'Negotiation',value),row('Closed','Closed Won',100000)]
            a,b,c,d,e=[answer(data,q,None) for q in QUESTIONS]
            for resp in (a,c,e):
                self.assertIn(name,resp)
                self.assertNotIn('Closed',resp)
            for resp in (b,d,e):
                self.assertIn(f'{value:,}',resp)
            self.assertIn('100,000',b)
            self.assertIn('Seller',d)
            self.assertIn('مغلق بنجاح',b)
    def test_minimal(self):
        calls=[]
        data=[[],row('Alice','New',15)]
        self.assertIn('Alice-id',answer(data,'ما حالة صفقة Alice؟',None))
        output=answer(data,'ماذا تنصح 0123456789 mail@test.invalid',lambda p:(calls.append(p) or (200,{'output':'نصيحة'})))
        self.assertEqual(output,'نصيحة')
        for s in ('Alice','Seller','0123456789','mail@test.invalid','secret text','Referral'):
            self.assertNotIn(s,calls[0])
        self.assertIn('15',calls[0])
    def test_empty(self):
        self.assertIn('لا توجد',answer([[],row('Lost','Closed Lost',57)],QUESTIONS[4],None))
        for q in QUESTIONS:
            self.assertIn('لا تتوفر',answer([],q,None))

    def test_selectors(self):
        first=row('Alice','Negotiation',504)
        first[0],first[8]='DEMO-019','Demo Rep 1'
        other=row('Ali','Closed Won',760)
        other[0],other[8]='DEMO-0190','Demo Rep 10'
        data=[[],first,other]
        for question in ('ما قيمة صفقات Demo Rep 1؟','ما حالة صفقة DEMO-019؟',
                         'كم عدد صفقات CompanyAlice؟','ما قيمة صفقات التفاوض؟'):
            out=answer(data,question,None)
            self.assertIn('504',out)
            self.assertNotIn('760',out)
        self.assertIn('تفاوض',answer(data,'ما حالة صفقة DEMO-019؟',None))
        self.assertIn('760',answer(data,'ما قيمة الصفقات الرابحة؟',None))
