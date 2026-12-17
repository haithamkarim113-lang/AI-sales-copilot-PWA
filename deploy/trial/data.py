"""Owner imports. The caller supplies an authenticated tenant and owns the transaction."""
import csv, datetime as dt, http.client, io, json, os, re, sqlite3, zipfile
from pathlib import Path
from urllib.parse import urlencode

HEADER = ['Lead ID','Lead Name','Company','Phone','Email','Source','Stage','Deal Value (EGP)','Assigned Rep','Last Contact Date','Next Action','Notes']
STAGES = ['New','Qualified','Proposal Sent','Negotiation','Follow Up','Closed Won','Closed Lost']
LIMIT = 2000
MAX_BYTES = 2*1024*1024

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS trial_data(
        tenant TEXT PRIMARY KEY NOT NULL, sheet TEXT UNIQUE, source TEXT NOT NULL,
        updated TEXT NOT NULL, n INTEGER NOT NULL, payload TEXT NOT NULL)""")

def status(db,tenant):
    result=db.execute("SELECT source,n,updated,sheet FROM trial_data WHERE tenant=?", (tenant,)).fetchone()
    src,n,updated,sheet=result or ('',0,'','')
    return dict(source=src,count=n,updated=updated,sheet=sheet or '')

def rows(db,tenant):
    result=db.execute('SELECT payload FROM trial_data WHERE tenant=?',(tenant,)).fetchone()
    return [HEADER.copy()]+(json.loads(result[0]) if result else [])

def delete(db,tenant):
    db.execute('DELETE FROM trial_data WHERE tenant=?',(tenant,))

def _validate(records):
    out={}
    header=next(records,[])
    if [str(v).strip() for v in header]!=HEADER:
        raise ValueError('Use the exact 12 template headers in row 1.')
    for i,record in enumerate(records,2):
        if i>LIMIT+1:
            raise ValueError('Maximum 2000 rows.')
        row=['' if v is None else str(v).strip() for v in record]
        if not any(row):
            continue
        def need(condition,message):
            if not condition: raise ValueError(f'Row {i}: {message}')
        need(len(row)<=12,'unexpected columns.')
        row+=['']*(12-len(row))
        need(all(row[k] for k in (0,1,6,7,8,9)), 'ID, name, stage, value, rep and date required.')
        need(all(len(v)<=(500 if j>=10 else 120) and v.isprintable() and not v.startswith('=') for j,v in enumerate(row)), 'invalid text, formula or long field.')
        need(row[0].casefold() not in out,'duplicate lead ID.')
        need(row[6] in STAGES, 'unknown stage.')
        need(re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.0+)?',row[7]),'expected whole EGP.')
        amount=int(row[7].split('.')[0].replace(',',''))
        need(amount<=999999999999,'amount too large.')
        row[7]=str(amount)
        try:
            need(dt.date.fromisoformat(row[9]).isoformat()==row[9], 'date must use YYYY-MM-DD.')
        except ValueError:
            raise ValueError(f'Row {i}: date must use YYYY-MM-DD.') from None
        out[row[0].casefold()]=row
    if not out: raise ValueError('No leads found.')
    return out

def _store(db,tenant,records,mode,source,sheet=None):
    if mode not in ('replace','update') or tenant is None or not str(tenant):
        raise ValueError('Invalid target or mode.')
    incoming=_validate(iter(records))
    if not db.in_transaction: db.execute('BEGIN IMMEDIATE')
    previous=status(db,tenant)
    if mode=='update':
        merged={r[0].casefold():r for r in rows(db,tenant)[1:]}
        merged.update(incoming)
        incoming=merged
        if previous['count']: source+=' + existing'
    if len(incoming)>LIMIT: raise ValueError('Result exceeds 2000 leads.')
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    try:
        db.execute("""INSERT INTO trial_data(tenant,sheet,source,updated,n,payload) VALUES(?,?,?,?,?,?)
        ON CONFLICT(tenant) DO UPDATE SET sheet=excluded.sheet,source=excluded.source,
        updated=excluded.updated,n=excluded.n,payload=excluded.payload""",
        (tenant,sheet or previous['sheet'] or None,source,now,len(incoming),json.dumps(list(incoming.values()),ensure_ascii=False)))
    except sqlite3.IntegrityError:
        raise ValueError('Sheet already assigned to a different customer.') from None
    return status(db,tenant)

def _excel(raw):
    import openpyxl, defusedxml
    buf=io.BytesIO(raw)
    with zipfile.ZipFile(buf) as z:
        if len(z.infolist())>128 or sum(f.file_size for f in z.infolist())>12*1024*1024:
            raise ValueError()
    book=openpyxl.load_workbook(buf,read_only=True,data_only=False,keep_links=False)
    try:
        sheet=book['Leads']
        if (sheet.max_column or 0)>12 or (sheet.max_row or 0)>LIMIT+1: raise ValueError()
        sheet.reset_dimensions()
        for i,record in enumerate(sheet.iter_rows()):
            if i>LIMIT or len(record)>12: raise ValueError()
            values=[]
            for cell in record:
                if cell.data_type in ('f','e','b'): raise ValueError()
                value=cell.value
                if isinstance(value,dt.datetime): value=value.date()
                values.append(value)
            yield values
    finally:
        book.close()

def upload(db,tenant,filename,raw,mode='replace'):
    if not raw or len(raw)>MAX_BYTES: raise ValueError('Upload a file up to 2 MiB.')
    ext=Path(filename).suffix.lower()
    if ext not in ('.csv','.xlsx'): raise ValueError('Use .xlsx or UTF-8 .csv.')
    try:
        if ext=='.xlsx':
            records=list(_excel(raw))
        else:
            records=[]
            for record in csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True):
                if len(records)>LIMIT or len(record)>12: raise ValueError()
                records.append(record)
    except Exception:
        raise ValueError('Invalid file. Check Leads tab, size, columns and formulas.') from None
    return _store(db,tenant,records,mode,'Excel' if ext=='.xlsx' else 'CSV')

def _request(host,path,body=None,headers=None):
    conn=http.client.HTTPSConnection(host,timeout=10)
    try:
        conn.request('POST' if body else 'GET',path,body,headers or {})
        response=conn.getresponse()
        if response.status!=200: raise ValueError()
        raw=response.read(5*1024*1024+1)
        if len(raw)>5*1024*1024: raise ValueError()
        return json.loads(raw)
    finally:
        conn.close()

def _fetch(sheet):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    base=Path(os.environ.get('TRIAL_GOOGLE_DIR','/google'))
    encrypted=(base/'grant.aes').read_bytes()
    auth=json.loads(AESGCM((base/'key').read_bytes()).decrypt(encrypted[:12],encrypted[12:],None))
    token=_request('oauth2.googleapis.com','/token',urlencode(auth),{'Content-Type':'application/x-www-form-urlencoded'})
    if token['scope']!='https://www.googleapis.com/auth/spreadsheets.readonly': raise ValueError()
    values=_request('sheets.googleapis.com',f'/v4/spreadsheets/{sheet}/values/Leads!A:M',headers={'Authorization':'Bearer '+token['access_token']})
    return values['values']

def google(db,tenant,sheet,mode='replace'):
    matched=re.fullmatch(r'(?:https://docs\.google\.com/spreadsheets/d/)?([a-zA-Z0-9_-]{20,128})(?:[/?#].*)?',sheet.strip())
    if not matched: raise ValueError('Invalid Google Sheet ID or URL.')
    sid=matched.group(1)
    if db.execute('SELECT 1 FROM trial_data WHERE sheet=? AND tenant<>?',(sid,tenant)).fetchone():
        raise ValueError('Sheet already assigned to a different customer.')
    try: records=_fetch(sid)
    except Exception:
        raise ValueError('Google refresh/read failed. Check reader access, grant and Leads tab. CSV/Excel available.') from None
    return _store(db,tenant,records,mode,'Google Sheets',sid)
