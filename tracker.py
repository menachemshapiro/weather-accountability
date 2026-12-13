"""Archive forecast snapshots and compare against separately labeled references."""
import argparse, csv, json, math, os, statistics, sys, time
from collections import defaultdict
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / 'config.json').read_text())
DATA = ROOT / 'data'
DOCS = ROOT / 'docs'
TZ = ZoneInfo(CFG['timezone'])
FIELDS = {'high':'temperature_2m_max','low':'temperature_2m_min','precip':'precipitation_sum','wind':'wind_speed_10m_max'}
BASE = {k:CFG[k] for k in ('latitude','longitude','timezone','elevation')}
FORECAST = 'https://api.open-meteo.com/v1/forecast'
ARCHIVE = 'https://archive-api.open-meteo.com/v1/archive'
PREVIOUS = 'https://previous-runs-api.open-meteo.com/v1/forecast'

def dump(path, obj, immutable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if immutable and path.exists(): return
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(',',':'), allow_nan=False)+'\n')
    tmp.replace(path)

def load(path): return json.loads(path.read_text())
def number(v): return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
def api(url, **params):
    full = url+'?'+urlencode({**BASE,**params})
    for attempt in range(3):
        try:
            with urlopen(Request(full,headers={'User-Agent':'weather-accountability/1.0'}),timeout=40) as response:
                result=json.load(response)
            if result.get('error'): raise ValueError(result.get('reason','API error'))
            return result
        except Exception as e:
            if attempt == 2: raise
            print(f'Retry {attempt+1}: {e}',file=sys.stderr); time.sleep(2**attempt)

def daily_rows(payload):
    d=payload['daily']
    for i,day in enumerate(d['time']):
        yield {'date':day, **{k:d.get(v,[None]*len(d['time']))[i] for k,v in FIELDS.items()}}

def now(): return datetime.now(timezone.utc)
def compare_snapshots(old,new):
    # Compare only identical future valid dates, ignoring rolling window boundaries,
    # current-day revisions and non-forecast response metadata.
    cutoff=max(old['local_date'],new['local_date'])
    a={r['date']:r for r in daily_rows(old['response']) if r['date']>cutoff}
    b={r['date']:r for r in daily_rows(new['response']) if r['date']>cutoff}
    pairs=[(a[d][k],b[d][k]) for d in a.keys() & b.keys() for k in FIELDS if number(a[d][k]) and number(b[d][k])]
    if not pairs: return None
    return {'changed':any(x!=y for x,y in pairs),'comparable_values':len(pairs)}

def model_update_stats(snapshots):
    result={}
    for model in CFG['models']:
        items=sorted(snapshots.get(model,[]),key=lambda s:s['captured_at'])
        # Use at most the most recent 28 days; quick setup reruns are not
        # evidence about the regular two-hour cadence.
        cutoff=now()-timedelta(days=28)
        items=[s for s in items if datetime.fromisoformat(s['captured_at'])>=cutoff]
        comparisons=[]; change_times=[]
        for a,b in zip(items,items[1:]):
            ta=datetime.fromisoformat(a['captured_at']); tb=datetime.fromisoformat(b['captured_at'])
            hours=(tb-ta).total_seconds()/3600
            if not 1.5<=hours<=3: continue
            diff=compare_snapshots(a,b)
            if diff is None: continue
            comparisons.append({'from':a['captured_at'],'to':b['captured_at'],**diff})
            if diff['changed']: change_times.append(tb)
        changed=sum(x['changed'] for x in comparisons)
        days=len({x['to'][:10] for x in comparisons})
        gaps=[(b-a).total_seconds()/3600 for a,b in zip(change_times,change_times[1:])]
        result[model]={'poll_interval_hours':CFG['models'][model].get('poll_interval_hours',2),
            'observed_days':days,'comparable_checks':len(comparisons),'changed_checks':changed,
            'unchanged_checks':len(comparisons)-changed,'last_detected_change':change_times[-1].isoformat() if change_times else None,
            'median_detected_change_gap_hours':round(statistics.median(gaps),1) if gaps else None,
            'review_ready':days>=14 and len(comparisons)>=100 and len(gaps)>=10,
            'recent_comparisons':comparisons[-12:],
            'note':'Observed changes in comparable daily values; not exact upstream issuance times.'}
    return result

def collect():
    errors={}; successes=0; skipped={}; attempted=0
    for model, info in CFG['models'].items():
        interval=info.get('poll_interval_hours',2)
        previous=sorted((DATA/'snapshots'/model).glob('*.json'))
        if interval>2 and previous:
            last=datetime.fromisoformat(load(previous[-1])['captured_at'])
            if now()-last<timedelta(hours=interval-0.25):
                skipped[model]='Not due under reviewed polling schedule'; continue
        attempted+=1
        try:
            raw=api(FORECAST,models=model,forecast_days=info['days'],daily=','.join(FIELDS.values()))
            captured=now(); local=captured.astimezone(TZ); slot='AM' if local.hour<12 else 'PM'
            rows=list(daily_rows(raw))
            if not any(number(r['high']) for r in rows): raise ValueError('No valid temperatures')
            stamp=captured.strftime('%Y%m%dT%H%M%S%fZ')
            dump(DATA/'snapshots'/model/(stamp+'.json'),{'model':model,'captured_at':captured.isoformat(),'local_date':local.date().isoformat(),'slot':slot,'response':raw},True)
            successes+=1
        except Exception as e: errors[model]=str(e); print(model,e,file=sys.stderr)
    report={'checked_at':now().isoformat(),'successful':successes,'attempted':attempted,'skipped':skipped,'errors':errors,'event':os.getenv('GITHUB_EVENT_NAME','local'),'run_id':os.getenv('GITHUB_RUN_ID'),'run_attempt':os.getenv('GITHUB_RUN_ATTEMPT')}
    dump(DATA/'collection-status.json',report)
    dump(DATA/'runs'/(now().strftime('%Y%m%dT%H%M%S%fZ')+'.json'),report,True)
    return successes if attempted else 1

def reference(start,end):
    if start>end: return
    raw=api(ARCHIVE,models='era5',start_date=start.isoformat(),end_date=end.isoformat(),daily=','.join(FIELDS.values()))
    fetched=now().isoformat()
    for row in daily_rows(raw):
        dump(DATA/'reference'/(row['date']+'.json'),{**row,'source':'ERA5 reanalysis (not station observations)','retrieved_at':fetched})

def station_rows():
    p=DATA/'station.csv'
    if not p.exists(): return {}
    result={}
    with p.open(newline='') as f:
        for r in csv.DictReader(f):
            date.fromisoformat(r['date']); result[r['date']]={'date':r['date'],'source':r['source'],**{k:float(r[k]) if r.get(k) else None for k in FIELDS}}
    return result

def backfill(start,end):
    for model in CFG['models']:
        for lead in range(1,8):
            path=DATA/'backtest'/model/f'{start}_{end}_{lead}.json'
            if path.exists(): continue
            suffix=f'_previous_day{lead}'
            fields=['temperature_2m','precipitation','wind_speed_10m']
            try:
                raw=api(PREVIOUS,models=model,start_date=start.isoformat(),end_date=end.isoformat(),hourly=','.join(x+suffix for x in fields))
                h=raw['hourly']; groups=defaultdict(list)
                for i,t in enumerate(h['time']): groups[t[:10]].append(i)
                rows=[]
                for day, indices in groups.items():
                    if len(indices)!=24: continue
                    vals=[[h.get(x+suffix,[None]*len(h['time']))[i] for i in indices] for x in fields]
                    t,p,w=vals
                    full=lambda x: all(number(v) for v in x)
                    rows.append({'date':day,'high':max(t) if full(t) else None,'low':min(t) if full(t) else None,'precip':round(sum(p),3) if full(p) else None,'wind':max(w) if full(w) else None})
                if not any(number(r['high']) for r in rows): raise ValueError('No complete historical temperature days')
                dump(path,{'model':model,'lead':lead,'rows':rows,'retrieved_at':now().isoformat()},True)
            except Exception as e: print(f'Backfill {model} {lead}: {e}',file=sys.stderr)

def build():
    refs={p.stem:load(p) for p in (DATA/'reference').glob('*.json')}
    station=station_rows(); cases={}; snapshots=0; latest={}; model_snapshots=defaultdict(list)
    for p in sorted((DATA/'snapshots').glob('*/*.json')):
        s=load(p); snapshots+=1; model_snapshots[s['model']].append(s)
        if s['captured_at']>latest.get(s['model'],{}).get('captured_at',''):
            latest[s['model']]={'captured_at':s['captured_at'],'rows':list(daily_rows(s['response']))}
        for r in daily_rows(s['response']):
            lead=(date.fromisoformat(r['date'])-date.fromisoformat(s['local_date'])).days
            if not 1<=lead<=14: continue
            key=('live',s['model'],r['date'],lead,s['slot'])
            if key not in cases or s['captured_at']<cases[key]['captured_at']:
                cases[key]={**r,'captured_at':s['captured_at']}
    for p in sorted((DATA/'backtest').glob('*/*.json')):
        s=load(p)
        for r in s['rows']: cases[('archive',s['model'],r['date'],s['lead'],'fixed')]=r
    rows=[]
    for (kind,model,day,lead,slot),f in sorted(cases.items()):
        for source,ref in [('era5',refs.get(day)),('station',station.get(day))]:
            if not ref: continue
            rows.append({'kind':kind,'model':model,'date':day,'lead':lead,'slot':slot,'reference':source,'forecast':{k:f.get(k) for k in FIELDS},'actual':{k:ref.get(k) for k in FIELDS},'captured_at':f.get('captured_at')})
    status=DATA/'collection-status.json'
    historical=DATA/'historical-import.json'
    runs=[load(p) for p in sorted((DATA/'runs').glob('*.json'))]
    cutoff=now()-timedelta(hours=24)
    scheduled={r.get('run_id') for r in runs if r.get('event')=='schedule' and r.get('run_id') and datetime.fromisoformat(r['checked_at'])>=cutoff and r['successful']>0}
    success_times=[v['captured_at'] for v in latest.values()]
    health={'scheduled_24h':len(scheduled),'last_success':max(success_times,default=None),'recent_runs':[r for r in runs if datetime.fromisoformat(r['checked_at'])>=cutoff]}
    dump(DOCS/'dashboard.json',{'config':CFG,'generated_at':now().isoformat(),'snapshots':snapshots,'latest':latest,'status':load(status) if status.exists() else None,'rows':rows,'historical_import':load(historical) if historical.exists() else None,'collection_health':health,'model_updates':model_update_stats(model_snapshots),'station_dates':len(station),'era5_dates':len(refs)})

def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['collect','reference','backfill','build','daily']); p.add_argument('--days',type=int,default=30); args=p.parse_args()
    today=now().astimezone(TZ).date(); end=today-timedelta(days=7); start=end-timedelta(days=args.days-1)
    if not 1<=args.days<=365: p.error('--days must be 1–365')
    if args.command=='collect': collect()
    elif args.command=='reference': reference(start,end)
    elif args.command=='backfill':
        reference(start,end); backfill(start,end)
    elif args.command=='daily':
        successes=collect()
        try: reference(start,end)
        except Exception as e: print('Reference unavailable:',e,file=sys.stderr)
        build()
        return 0 if successes else 2
    build(); return 0
if __name__=='__main__': sys.exit(main())
