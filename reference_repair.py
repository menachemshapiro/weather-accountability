"""Daily reference repair; only request missing/incomplete dates."""
from datetime import timedelta
import tracker as t

def missing_ranges(start,end):
    days=[]
    day=start
    while day<=end:
        path=t.DATA/'reference'/(day.isoformat()+'.json')
        row=t.load(path) if path.exists() else {}
        if not all(t.number(row.get(k)) for k in t.FIELDS):
            days.append(day)
        day+=timedelta(days=1)
    ranges=[]
    for day in days:
        if ranges and day==ranges[-1][1]+timedelta(days=1):
            ranges[-1]=(ranges[-1][0],day)
        else:
            ranges.append((day,day))
    return ranges

def run():
    end=t.now().astimezone(t.TZ).date()-timedelta(days=7)
    for start,finish in missing_ranges(end-timedelta(days=29),end):
        print('Fetching missing reference:',start,finish,flush=True)
        t.reference(start,finish)
if __name__=='__main__': run()
