"""Stage explicitly reviewed small-mark rows from an authenticated index snapshot.

This is offline and never writes inside public. A reviewer supplies approved
office/event pairs, exact dates, location selection and optional deadlines.
Every value is checked against the original official table before staging.
"""
import argparse
from copy import deepcopy
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import json,re,unicodedata
from pathlib import Path
from stage_landscape import PREFS,normalized,comparable,parse_date
SOURCE='https://www.post.japanpost.jp/enjoy/culture/stamp/small/index.php'
DATE=r'\d{4}年\s*\d{1,2}月\s*\d{1,2}日'
PERIOD=re.compile('('+DATE+r')(?:\([月火水木金土日]\))?\s*[〜～~]\s*('+DATE+r')(?:\([月火水木金土日]\))?')

class Tables(HTMLParser):
    def __init__(self):
        super().__init__();self.active=False;self.rows=[];self.row=None;self.cell=None;self.tables=[]
    def handle_starttag(self,t,a):
        if t=='table' and 'k_waku' in dict(a).get('class','').split():
            if self.active:raise ValueError('Unexpected nested event table')
            self.active=True;self.rows=[]
        if not self.active:return
        if t=='tr':self.row=[]
        if t=='td' and self.row is not None:self.cell=[]
        if t=='br' and self.cell is not None:self.cell.append(' ')
    def handle_data(self,s):
        if self.active and self.cell is not None:self.cell.append(s)
    def handle_endtag(self,t):
        if not self.active:return
        if t=='td' and self.cell is not None:
            self.row.append(normalized(''.join(self.cell)));self.cell=None
        if t=='tr' and self.row is not None:
            self.rows.append(self.row);self.row=None
        if t=='table':
            self.tables.append(self.rows);self.active=False

def extract(html):
    p=Tables();p.feed(html)
    if p.active or not p.tables:raise ValueError('No complete small-mark tables')
    result={}
    for table in p.tables:
        if not table or len(table[0])!=1:raise ValueError('Unrecognized office heading')
        office=table[0][0];fields={}
        for r in table[1:]:
            if len(r)<2:continue
            k=r[0].rstrip(':').strip()
            if k in fields:raise ValueError('Duplicate small-mark field')
            fields[k]=r[1]
        event=fields.get('記念事項名称');period=PERIOD.fullmatch(fields.get('使用期間',''))
        if not office.endswith('郵便局') or not event or not period:raise ValueError('Unrecognized small-mark identity or period')
        start,end=map(parse_date,period.groups())
        if start>end:raise ValueError('Reversed use period')
        key=(normalized(office),normalized(event),start)
        if key in result:raise ValueError('Duplicate small-mark identity')
        result[key]=(end,fields)
    return result

def text_has_date(text,day):
    d=date.fromisoformat(day)
    patterns=[f'{d.year}/{d.month}/{d.day}',f'{d.year}/{d.month:02}/{d.day:02}',f'{d.year}年{d.month}月{d.day}日',f'{d.year}年{d.month:02}月{d.day:02}日']
    return any(re.search(r'(?<![0-9])'+re.escape(x)+r'(?![0-9])',normalized(text)) for x in patterns)

def stage(catalog,html,approvals,checked_date):
    records=extract(html);output=deepcopy(catalog);rows=output['marks'];report=[]
    for a in approvals:
        office,event,start=normalized(a['office']),normalized(a['event']),a['start']
        end,f=records[(office,event,start)]
        if end!=a['end'] or date.fromisoformat(start)<=date.fromisoformat(checked_date):raise ValueError('Dates not confirmed for upcoming record')
        name=office+'｜'+event
        key=unicodedata.normalize('NFKC',name+'|'+start)
        rid='jp-small-'+sha256(key.encode()).hexdigest()[:20]
        if any(m['id']==rid or (m['kind']=='小型印' and normalized(m['name'])==normalized(name) and m.get('start')==start) for m in rows):raise ValueError('Existing small-mark identity; no overwrite')
        pref=a['pref'];address=a['address']
        if pref not in PREFS or not address.startswith(pref) or len(address)<=len(pref):raise ValueError('Unconfirmed prefecture')
        if not all(comparable(part) in comparable(f.get('開設場所','')+' '+f.get('郵便局住所','')+' '+f.get('備考','')) for part in a['address_evidence']):raise ValueError('Address evidence not found')
        if comparable(address) not in comparable(' '.join(a['address_evidence'])):raise ValueError('Exact address not supported')
        row=dict(id=rid,name=name,kind='小型印',pref=pref,address=address,start=start,end=end,tags=a.get('tags',''),source=SOURCE,owned=False,status='使用予定')
        for k in ('firstDeadline','deadline'):
            if k in a:
                if not text_has_date(f.get('備考',''),a[k]) or not date.fromisoformat(a[k])<=date.fromisoformat(start if k=='firstDeadline' else end):raise ValueError('Unconfirmed deadline')
                row[k]=a[k]
        rows.append(row);report.append({'id':rid,'office':office,'event':event,'start':start,'end':end})
    if len({m['id'] for m in rows})!=len(rows):raise ValueError('Duplicate catalog ID')
    return output,report

def main():
    p=argparse.ArgumentParser();p.add_argument('--catalog',type=Path,required=True);p.add_argument('--html',type=Path,required=True);p.add_argument('--approvals',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts:p.error('Review outside public only')
    plan=json.loads(a.approvals.read_text(encoding='utf-8'));html=a.html.read_bytes().decode('utf-8')
    if sha256(html.encode()).hexdigest()!=plan['html_sha256']:p.error('Snapshot hash differs')
    result,report=stage(json.loads(a.catalog.read_text(encoding='utf-8')),html,plan['approvals'],plan['checked_date'])
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for n,d in [('candidate-feed.json',result),('report.json',report)]: (a.output_dir/n).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Staged',len(report),'reviewed small marks; total',len(result['marks']))
if __name__=='__main__':main()
