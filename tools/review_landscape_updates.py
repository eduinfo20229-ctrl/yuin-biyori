"""Bounded follow-up of authenticated first-page index evidence.

Collect unseen detail URLs and recently dated known designs for explicit
change/abolition review. No image downloads, guesses, publication or catalog
writes. Absence from an index is never evidence of abolition.
"""
import argparse
from datetime import date,datetime,timedelta,timezone
from hashlib import sha256
from html.parser import HTMLParser
import json,re,time
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
from reconcile_postal_index import reconcile
from review_index_changes import AGENT,ROBOTS,DETAIL,read_page
from stage_landscape import ROOT,facts,normalized,comparable
from stage_retired import retired_fact,BANNER,SCHEDULED_BANNER

MAX_DETAILS=6
KNOWN_FIELDS={'使用開始日','使用終了日','使用期間','廃止日','廃止年月日','最終使用日','意匠図案説明','図案作成者名','備考','郵便局名','開設場所','郵便局住所','住所','所在地','開設時間'}

def require(ok,msg):
    if not ok:raise ValueError(msg)

class Detail(HTMLParser):
    def __init__(self):
        super().__init__();self.captures=[];self.parts=[];self.headings=[];self.images=[]
    def handle_starttag(self,t,a):
        attrs=dict(a)
        if t in ('dt','dd','th','td','h1','h2','h3'):self.captures.append([t,[]])
        if t in ('br','p','div','li'):
            for _,chars in self.captures:chars.append(' ')
        if t=='img' and attrs.get('src'):self.images.append(attrs)
    def handle_data(self,d):
        for _,chars in self.captures:chars.append(d)
    def handle_endtag(self,t):
        for i in range(len(self.captures)-1,-1,-1):
            if self.captures[i][0]==t:
                tag,chars=self.captures.pop(i);value=' '.join(''.join(chars).split()).strip(' ：:')
                if tag.startswith('h'):self.headings.append(value)
                else:self.parts.append((tag,value))
                break
    def fields(self):
        result={}
        for (tag,key),(nt,value) in zip(self.parts,self.parts[1:]):
            if tag in ('dt','th','td') and nt in ('dd','td') and key in KNOWN_FIELDS and value:
                require(key not in result or result[key]==value,'Conflicting detail field: '+key)
                result[key]=value
        return result

def parse_detail(source,html,pref):
    require(DETAIL.fullmatch(source) and pref in {str(i) for i in range(1,48)},'Invalid detail identity')
    page=Detail();page.feed(html);fields=page.fields()
    require(fields.get('郵便局名') and any(fields.get(k) for k in
        ('使用開始日','使用終了日','使用期間','廃止日','廃止年月日','最終使用日','意匠図案説明')),
        'Missing identity or official date/design fields')
    imgs=[]
    for im in page.images:
        if '風景印' in im.get('alt',''):
            u=urljoin(source,im['src']);p=urlsplit(u)
            if p.scheme=='https' and p.netloc=='www.post.japanpost.jp':imgs.append(u)
    return dict(source=source,prefecture_ids=[pref],headings=page.headings,fields=fields,
        image_urls=sorted(set(imgs)))

def plan(catalog,baseline,progress,report,raw):
    audit=reconcile(catalog,baseline,progress,report,raw)
    day=date.fromisoformat(audit['checked_date_jst'])
    tasks=[];seen=set()
    def add(item,pref,why):
        source=ROOT+'detail.php?id='+str(item)
        if source not in seen:
            seen.add(source);tasks.append(dict(source=source,prefecture_id=pref,reason=why))
    for p in audit['landscape']:
        for i in p['unknown_detail_ids']:add(i,p['prefecture_id'],'unseen-first-page-detail')
    known={}
    for m in catalog['marks']:
        if m['kind']=='風景印' and DETAIL.fullmatch(m.get('source','')):
            known.setdefault(m['source'],[]).append(m)
    # A known detail moving onto the first page can indicate a revised
    # announcement (including a retirement of a long-established mark).
    # Its stored start date may be decades old. Never infer the change just
    # from list movement, and don't automatically revisit unresolved old IDs.
    for p in audit['landscape']:
        for i in p['already_published']:
            source=ROOT+'detail.php?id='+str(i)
            rows=known.get(source,[])
            if len(rows)==1 and rows[0].get('status')!='使用終了':
                add(i,p['prefecture_id'],'published-detail-new-to-first-page')
    recent=[]
    for p in report['prefectures']:
        pref=p['prefecture_id']
        for i in p['ids']:
            source=ROOT+'detail.php?id='+str(i)
            rows=known.get(source,[])
            if len(rows)!=1:continue
            m=rows[0];days=[]
            for k in ('start','end','abolished'):
                try: d=date.fromisoformat(m.get(k,''))
                except (ValueError,TypeError):continue
                if day-timedelta(days=30)<=d<=day+timedelta(days=60):days.append(abs((d-day).days))
            if days:recent.append((min(days),int(pref),i))
    # Newly indexed URLs first, then resurfaced known details, then near-term dates.
    for _,pref,i in sorted(recent):add(i,str(pref),'near-term-published-use-date')
    return dict(checked_date_jst=day.isoformat(),tasks=tasks[:MAX_DETAILS],
                deferred=tasks[MAX_DETAILS:],max_details=MAX_DETAILS,review_only=True)

def classify(catalog,rec,day):
    source=rec['source'];matched=[m for m in catalog['marks'] if m.get('source')==source]
    note=normalized(rec['fields'].get('備考'))
    try:
        if BANNER.match(note) or SCHEDULED_BANNER.match(note):
            observed=retired_fact(rec,allow_scheduled=True,as_of=day);explicit_abolition=True
        else:
            require('廃止' not in note and '使用終了' not in note,'Possible retirement requires explicit evidence')
            observed,_=facts(rec);explicit_abolition=False
        if not explicit_abolition and observed['start']>day and '新規で使用する風景印のデザインを掲載します。' in note:
            observed['status']='使用予定'
        if len(matched)>1:return dict(status='ambiguous-published-source',observed=observed)
        if not matched:
            same=[m['id'] for m in catalog['marks'] if m['kind']=='風景印' and
                  m.get('pref')==observed['pref'] and normalized(m.get('name'))==observed['name']]
            return dict(status='possible-design-variant-review' if same else 'new-detail-review',
                        observed=observed,related_ids=same,explicit_abolition=explicit_abolition)
        m=matched[0]
        if m['kind']!='風景印' or m.get('pref')!=observed['pref'] or normalized(m.get('name'))!=observed['name']:
            return dict(status='identity-conflict-review',catalog_id=m['id'],observed=observed)
        changes={}
        for k in ('address','start','end','abolished','status'):
            v=observed.get(k)
            if not v or (k=='status' and v=='不明'):continue
            old=m.get(k,'')
            if (comparable(old)!=comparable(v) if k=='address' else old!=v):
                changes[k]={'published':old,'official':v}
        return dict(status='metadata-change-review' if changes else 'matched-known-facts',
                    catalog_id=m['id'],changes=changes,observed=observed,explicit_abolition=explicit_abolition)
    except (ValueError,KeyError,TypeError) as exc:
        return dict(status='ambiguous-detail-review',reason=str(exc))

def collect(catalog,planned,index_report,output,get=None,sleep=time.sleep):
    require('public' not in output.resolve().parts,'Review outside public only')
    require(planned.get('review_only') is True and len(planned['tasks'])<=MAX_DETAILS,'Unexpected scope')
    require(planned.get('checked_date_jst')==datetime.fromisoformat(index_report['checked_at']).astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat(),'Review day mismatch')
    output.mkdir(parents=True,exist_ok=True)
    result=dict(review_only=True,complete=False,plan=planned,details=[],errors=[])
    def save():
        (output/'landscape-detail-review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def default_get(u):return read_page(u,include_detail=True)
    get=get or default_get
    try:
        if planned['tasks']:
            previous=index_report.get('minimum_delay_seconds',8)
            require(isinstance(previous,(int,float)) and 8<=previous<=3600,'Invalid prior delay')
            sleep(previous) # do not burst immediately after the last index request
            robot_text=get(ROBOTS)
            require(re.search(r'^\s*User-agent\s*:',robot_text,re.I|re.M),'Unrecognized robots.txt')
            (output/'robots.txt').write_bytes(robot_text.encode())
            result['robots_sha256']=sha256(robot_text.encode()).hexdigest()
            robot=RobotFileParser();robot.parse(robot_text.splitlines())
            rate=robot.request_rate(AGENT)
            delay=max(8,robot.crawl_delay(AGENT) or 0,rate.seconds/rate.requests if rate and rate.requests else 0)
            result['minimum_delay_seconds']=delay
            seen=set()
            for item in planned['tasks']:
                u=item['source'];pref=item['prefecture_id']
                require(DETAIL.fullmatch(u) and u not in seen,'Unexpected or duplicate detail URL')
                seen.add(u)
                require(robot.can_fetch(AGENT,u),'robots restriction')
                sleep(delay);html=get(u)
                rid=DETAIL.fullmatch(u).group(1)
                (output/('detail-'+rid+'.html')).write_bytes(html.encode())
                rec=parse_detail(u,html,pref)
                rec['retrieved_at']=datetime.now(timezone.utc).isoformat()
                result['details'].append(dict(task=item,html_sha256=sha256(html.encode()).hexdigest(),
                    record=rec,classification=classify(catalog,rec,planned['checked_date_jst'])))
                save()
        result['complete']=True
    except Exception as exc:
        result['errors'].append(dict(type=type(exc).__name__,message=str(exc)));save();raise
    save();return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','raw','output-dir'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--plan-only',action='store_true');a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Review outside public only')
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    c=read(a.catalog);report=read(a.raw/'index-review.json')
    planned=plan(c,read(a.baseline),read(a.progress),report,a.raw)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'detail-plan.json').write_text(json.dumps(planned,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Planned detail follow-up:',len(planned['tasks']),'deferred:',len(planned['deferred']))
    if not a.plan_only:collect(c,planned,report,a.output_dir)
if __name__=='__main__':main()
