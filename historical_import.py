"""Resumable monthly import of fixed-lead historical model forecasts."""
from datetime import date, datetime, timedelta, timezone
from collections import defaultdict
import sys, time
import tracker as t

START=date(2024,1,1)
STATE=t.DATA/'historical-import.json'
VARS=('temperature_2m','precipitation','wind_speed_10m')

def next_month(d):
    return date(d.year+(d.month==12), d.month%12+1,1)

def month_ranges(today):
    cutoff=today-timedelta(days=7)
    d=START; months=[]
    while next_month(d)-timedelta(days=1)<=cutoff:
        months.append((d,next_month(d)-timedelta(days=1)))
        d=next_month(d)
    return list(reversed(months))

def aggregate(hourly, lead):
    groups=defaultdict(list)
    for i,stamp in enumerate(hourly['time']):
        local=datetime.fromtimestamp(stamp,timezone.utc).astimezone(t.TZ)
        groups[local.date()].append(i)
    suffix=f'_previous_day{lead}'
    rows=[]
    for day,inds in sorted(groups.items()):
        a=datetime.combine(day,datetime.min.time(),t.TZ).timestamp()
        b=datetime.combine(day+timedelta(days=1),datetime.min.time(),t.TZ).timestamp()
        expected=int((b-a)/3600)
        if len(inds)!=expected: continue
        values=[[hourly.get(v+suffix,[None]*len(hourly['time']))[i] for i in inds] for v in VARS]
        temp,rain,wind=values
        full=lambda vals: all(t.number(x) for x in vals)
        rows.append({'date':day.isoformat(),'high':max(temp) if full(temp) else None,'low':min(temp) if full(temp) else None,'precip':round(sum(rain),3) if full(rain) else None,'wind':max(wind) if full(wind) else None})
    return rows

def run(limit=6):
    state=t.load(STATE) if STATE.exists() else {'months':{}}
    months=month_ranges(t.now().astimezone(t.TZ).date())
    state['target_months']=len(months)
    state['target_start']=START.isoformat()
    state['target_end']=months[0][1].isoformat() if months else None
    done=0
    for start,end in months:
        key=start.strftime('%Y-%m')
        entry=state['months'].setdefault(key,{'models':{},'reference':False})
        if entry['reference'] and all(entry['models'].get(m,{}).get('status') in ('ok','no_data') for m in t.CFG['models']): continue
        if done>=limit: break
        done+=1
        if not entry['reference']:
            try:
                t.reference(start,end); entry['reference']=True
            except Exception as e:
                entry['reference_error']=str(e); print('Reference',key,e,file=sys.stderr)
        for model in t.CFG['models']:
            if entry['models'].get(model,{}).get('status') in ('ok','no_data'): continue
            try:
                fields=','.join(f'{v}_previous_day{lead}' for lead in range(1,8) for v in VARS)
                raw=t.api(t.PREVIOUS,models=model,start_date=start.isoformat(),end_date=end.isoformat(),hourly=fields,timeformat='unixtime')
                counts={}
                for lead in range(1,8):
                    rows=aggregate(raw['hourly'],lead)
                    rows=[r for r in rows if start.isoformat()<=r['date']<=end.isoformat() and any(t.number(r[k]) for k in t.FIELDS)]
                    counts[str(lead)]=len(rows)
                    if rows:
                        t.dump(t.DATA/'backtest'/model/f'{start}_{end}_{lead}.json',{'model':model,'lead':lead,'rows':rows,'retrieved_at':t.now().isoformat()},True)
                entry['models'][model]={'status':'ok' if any(counts.values()) else 'no_data','days_by_lead':counts}
            except Exception as e:
                # Permanent unsupported requests should not starve the remaining months.
                msg=str(e); status='no_data' if 'HTTP Error 400' in msg else 'error'
                entry['models'][model]={'status':status,'error':msg}
                print(key,model,msg,file=sys.stderr)
            state['updated_at']=t.now().isoformat()
            t.dump(STATE,state)
        print(key,entry,flush=True)
    state['updated_at']=t.now().isoformat()
    t.dump(STATE,state)
    t.build()

if __name__=='__main__':
    run(int(sys.argv[1]) if len(sys.argv)>1 else 6)
