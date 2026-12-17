import csv, io, sqlite3, unittest
from unittest.mock import patch
from pathlib import Path
import openpyxl
import data

def row(key='A',value='1,000'):
    return [key,'اسم عميل','','','','','New',value,'مدير','2026-03-01','','']

def encoded(*items):
    dst=io.StringIO()
    csv.writer(dst).writerows([data.HEADER,*items])
    return dst.getvalue().encode('utf-8-sig')

def workbook(items):
    book=openpyxl.load_workbook(Path(__file__).with_name('template.xlsx'))
    for item in items: book['Leads'].append(item)
    dst=io.BytesIO()
    book.save(dst)
    return dst.getvalue()

class DataTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        data.init(self.db)
        data.upload(self.db,'A','leads.csv',encoded(row(),row('B')))
        self.db.commit()

    def test_isolation(self):
        data.upload(self.db,'B','leads.csv',encoded(row(value='2')))
        self.assertEqual(data.rows(self.db,'A')[1][7],'1000')
        data.delete(self.db,'A')
        self.assertEqual(data.rows(self.db,'A'),[data.HEADER])
        self.assertEqual(data.rows(self.db,'B')[1][7],'2')

    def test_update(self):
        payload=workbook([row('a',888),row('C')])
        for _ in range(2):
            data.upload(self.db,'A','leads.xlsx',payload,'update')
            self.assertEqual(data.status(self.db,'A')['count'],3)
        self.assertEqual(data.rows(self.db,'A')[1][7],'888')
        data.upload(self.db,'A','leads.xlsx',payload)
        self.assertEqual(data.status(self.db,'A')['count'],2)

    def test_reject(self):
        old=data.rows(self.db,'A')
        for x in [encoded(row(),row('a')),encoded(row(value='-1')),encoded(row(value='12,12')),
                  encoded(*[row(str(i)) for i in range(2001)]),b'bad',b'x'*(data.MAX_BYTES+1)]:
            with self.assertRaises(ValueError): data.upload(self.db,'A','x.csv',x)
        with self.assertRaises(ValueError): data.upload(self.db,'A','x.xlsx',workbook([row(value='=1+1')]))
        self.assertEqual(old,data.rows(self.db,'A'))

    def test_mapping(self):
        sid='x'*40
        with patch.object(data,'_fetch',return_value=[data.HEADER,row()]) as get:
            data.google(self.db,'A','https://docs.google.com/spreadsheets/d/'+sid+'/edit')
            with self.assertRaises(ValueError): data.google(self.db,'B',sid)
            get.assert_called_once_with(sid)
            data.delete(self.db,'A')
            data.google(self.db,'B',sid)
            self.assertEqual(data.status(self.db,'B')['sheet'],sid)

if __name__=='__main__': unittest.main()
