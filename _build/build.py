import json, datetime as dt, sys, os, hashlib, re
from exams import C
OUT=os.environ.get('OUT','site')
EXAMS=json.load(open('exams.json'))
OUTLINES=json.load(open('outlines.json'))
OUTLINE_PDFS=json.load(open('outline_pdfs.json'))
try: JOBS=json.load(open('../data/jobs.json'))
except Exception: JOBS=[]
try: ACCESS=json.load(open('access.json'))
except Exception: ACCESS={'iter':0,'wraps':{}}
try: DIRECTORY=json.load(open('directory_enc.json'))
except Exception: DIRECTORY={}
try: JOB_FORM=json.load(open('config.json')).get('jobForm','')
except Exception: JOB_FORM=''
READINGS=json.load(open('readings.json'))
raw=json.load(open('students.json'))
students={r:sorted({c.split('-')[0] for c in v['c']}) for r,v in raw.items()}
sections={r:sorted(v['c']) for r,v in raw.items()}
links=json.load(open('links.json'))
CLASSES=json.load(open('classes.json'))
# Classes the schedule sheet doesn't carry: the even-numbered FSA and OC evening sessions (two per night, sheet lists the first). They survive the daily parse.
try:
    _have={(k['c'],k['n'],k['d']) for k in CLASSES}
    for k in json.load(open('extra_classes.json')):
        if (k['c'],k['n'],k['d']) in _have: continue
        CLASSES.append(dict(k,id=f"{k['c'].lower()}-{k['n']}-{k['d']}"))
    CLASSES.sort(key=lambda k:(k['d'],k['s'],k['c']))
except FileNotFoundError: pass
try: CAMPUS=json.load(open('campus.json'))
except Exception: CAMPUS={'title':'','events':[]}
EVENTS=CAMPUS.get('events',[])
RESULTS=open('results_enc.json').read()
names={r:' '.join(v['n'].split()) for r,v in raw.items()}
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
def utc(d,s,add=0):
    t=dt.datetime.fromisoformat(f"{d}T{s}:00").replace(tzinfo=IST)+dt.timedelta(minutes=add)
    return t.astimezone(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
def esc(s): return s.replace('\\','\\\\').replace(',','\\,').replace(';','\\;').replace('\n','\\n')
# Version bumps only when the schedule data changes, so unchanged runs produce identical files
_h=hashlib.sha256((json.dumps(EXAMS,sort_keys=True)+json.dumps(CLASSES,sort_keys=True)+open('../data/schedule.json').read()).encode()).hexdigest()
try: _v=json.load(open('version.json'))
except Exception: _v={'hash':'','version':1,'stamp':dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}
if _v['hash']!=_h:
    if _v['hash']: _v['version']+=1
    _v['hash']=_h; _v['stamp']=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    json.dump(_v,open('version.json','w'),indent=1)
SCHEDULE_VERSION=_v['version']; stamp=_v['stamp']
def ics(exams,name,key):
    L=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//IIMXamday//Term VI Exams//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH',
       'X-WR-CALNAME:'+esc(name),'X-WR-TIMEZONE:Asia/Kolkata','REFRESH-INTERVAL;VALUE=DURATION:PT6H','X-PUBLISHED-TTL:PT6H']
    for e in exams:
        cn,fac=C[e['c']]
        desc=f"{cn} ({e['c']}) {e['t']}\n{fac}\nTerm VI, EMP MMS Batch 02, IIM Indore. Dates are tentative."
        if e['x']: desc+="\nStart time taken from the session slot, not stated in the schedule."
        L+=['BEGIN:VEVENT',f"UID:{e['id']}-{key}@term5-exams.iimidr",f'DTSTAMP:{stamp}',f'SEQUENCE:{SCHEDULE_VERSION}',
            f"DTSTART:{utc(e['d'],e['s'])}",f"DTEND:{utc(e['d'],e['s'],75)}",
            'SUMMARY:'+esc(f"{e['c']} {e['t']} exam"),'DESCRIPTION:'+esc(desc),'STATUS:CONFIRMED',
            'BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+esc(f"{e['c']} {e['t']} tomorrow"),'TRIGGER:-P1D','END:VALARM',
            'BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+esc(f"{e['c']} {e['t']} in 1 hour"),'TRIGGER:-PT1H','END:VALARM',
            'END:VEVENT']
    L.append('END:VCALENDAR')
    out=[]
    for l in L:  # fold at 73 octets
        while len(l.encode())>73:
            out.append(l[:73]); l=' '+l[73:]
        out.append(l)
    return '\r\n'.join(out)+'\r\n'
def class_ics(cls,name,key):
    L=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//IIMXamday//Classes//EN','CALSCALE:GREGORIAN','METHOD:PUBLISH',
       'X-WR-CALNAME:'+esc(name),'X-WR-TIMEZONE:Asia/Kolkata','REFRESH-INTERVAL;VALUE=DURATION:PT6H','X-PUBLISHED-TTL:PT6H']
    for k in cls:
        code,_,sec=k['c'].partition('-');cn,fac=C[code]
        title=f"{code}{' '+sec if sec else ''} class {k['n']}"
        desc=f"{cn}{' (Section '+sec+')' if sec else ''}, session {k['n']}\n{fac}\nTerm VI online class, EMP MMS Batch 02, IIM Indore."
        if k.get('room'): desc+=f"\nRoom {k['room']}"
        L+=['BEGIN:VEVENT',f"UID:{k['id']}-{key}@iimxamday",f'DTSTAMP:{stamp}',f'SEQUENCE:{SCHEDULE_VERSION}',
            f"DTSTART:{utc(k['d'],k['s'])}",'DTEND:'+utc(k['d'],k['e']),'SUMMARY:'+esc(title),'DESCRIPTION:'+esc(desc)]
        if k.get('room'): L.append('LOCATION:'+esc('IIM Indore, '+k['room']))
        L+=['BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+esc(title+' in 5 minutes'),'TRIGGER:-PT5M','END:VALARM','END:VEVENT']
    for ev in EVENTS:
        L+=['BEGIN:VEVENT',f"UID:{ev['id']}-{key}@iimxamday",f'DTSTAMP:{stamp}',f'SEQUENCE:{SCHEDULE_VERSION}',
            f"DTSTART:{utc(ev['d'],ev['s'])}",'DTEND:'+utc(ev['d'],ev['e']),'SUMMARY:'+esc(ev['t']),
            'DESCRIPTION:'+esc((ev.get('note') or '')+('\n' if ev.get('note') else '')+'Term VI, EMP MMS Batch 02.'),'END:VEVENT']
    L.append('END:VCALENDAR')
    out=[]
    for l in L:
        while len(l.encode())>73: out.append(l[:73]); l=' '+l[73:]
        out.append(l)
    return '\r\n'.join(out)+'\r\n'
def mine(r): return [e for e in EXAMS if e['c'] in students[r]]
if __name__=='__main__':
    feedbase=sys.argv[1] if len(sys.argv)>1 else ''
    for r in students:
        open(f'{OUT}/feeds/{r}.ics','w',newline='').write(ics(mine(r),'IIMXamday '+r,r))
    for r in students:
        mc=[k for k in CLASSES if k['c'] in sections[r] or ('-' not in k['c'] and any(s.split('-')[0]==k['c'] for s in sections[r]))]
        open(f'{OUT}/feeds/{r}-classes.ics','w',newline='').write(class_ics(mc,'IIMXamday classes '+r,r))
    open(OUT+'/feeds/all-exams.ics','w',newline='').write(ics(EXAMS,'IIMXamday (all courses)','all'))
    pack=json.dumps({'results':json.loads(RESULTS),'jobs':JOBS,'directory':DIRECTORY},ensure_ascii=False,separators=(',',':'))
    packname='data-'+hashlib.sha256(pack.encode()).hexdigest()[:10]+'.json'
    os.makedirs(OUT+'/pack',exist_ok=True)
    for old in os.listdir(OUT+'/pack'):
        if old.endswith('.json') and old!=packname: os.remove(OUT+'/pack/'+old)
    open(OUT+'/pack/'+packname,'w').write(pack)
    html=open('template.html').read()
    html=(html.replace('__STUDENTS__',json.dumps(students,separators=(',',':')))
              .replace('__PACK__','pack/'+packname)
              .replace('__ACCESS__',json.dumps(ACCESS,separators=(',',':')))
              .replace('__JOB_FORM__',json.dumps(JOB_FORM))
              .replace('__READINGS__',json.dumps(READINGS,ensure_ascii=False,separators=(',',':')))
              .replace('__OUTLINES__',json.dumps(OUTLINES,separators=(',',':')))
              .replace('__OUTLINE_PDFS__',json.dumps(OUTLINE_PDFS,separators=(',',':')))
              .replace('__EVENTS__',json.dumps(EVENTS,ensure_ascii=False,separators=(',',':')))
              .replace('__CLASSES__',json.dumps(CLASSES,separators=(',',':')))
              .replace('__SECTIONS__',json.dumps(sections,separators=(',',':')))
              .replace('__LINKS__',json.dumps(links,separators=(',',':')))
              .replace('__NAMES__',json.dumps(names,separators=(',',':'),ensure_ascii=False))
              .replace('__EXAMS__',json.dumps(EXAMS,separators=(',',':')))
              .replace('__COURSES__',json.dumps(C,separators=(',',':')))
              .replace('__VERSION__',str(SCHEDULE_VERSION))
              .replace('__SYNCED__',dt.datetime.strptime(stamp,'%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc).astimezone(IST).strftime('%d %b %Y, %I:%M %p IST'))
              .replace('__FEED_BASE__',feedbase))
    open(OUT+'/index.html','w').write(html)
    sw=open(OUT+'/sw.js').read()
    open(OUT+'/sw.js','w').write(re.sub(r'iimxamday-v\d+',f'iimxamday-v{SCHEDULE_VERSION}',sw))
    print(len(students),'feeds; html',len(html))
