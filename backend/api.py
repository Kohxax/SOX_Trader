import asyncio
from bisect import bisect_right
from datetime import timedelta
from statistics import mean, stdev
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from db import *

app = FastAPI(on_startup=[init])

@app.get("/api/bars/{symbol}/{period}")
def candles(symbol:str,period:str,include_trades:bool=False):
    from market import local, symbols
    if symbol not in symbols or period not in ("1","5","15","60","D"):
        return dict(rows=[],trades=[]) if include_trades else []
    with db.connect() as c:
        rows = c.scalar(text("select data from snapshot where id=:i"),
            dict(i=100*symbols.index(symbol)+(90 if period=="D" else int(period))+10)) or []
        if not include_trades:
            return rows
        if not rows:
            return dict(rows=[],trades=[])

        times = [row["time"] for row in rows]
        daily = period == "D"
        seconds = 0 if daily else int(period)*60
        end = int((local(times[-1])+timedelta(days=1)).timestamp()) if daily else times[-1]+seconds
        fills = c.execute(text("""select ts,data->>'side' from journal
            where kind='fill' and data->>'symbol'=:symbol and ts>=:start and ts<:end"""),
            dict(symbol=symbol,start=times[0],end=end))
        trades = set()
        for ts,side in fills:
            bar = times[bisect_right(times,ts)-1]
            if (local(ts).date() == local(bar).date() if daily else ts < bar+seconds):
                trades.add((bar,side))
        return dict(rows=rows,trades=[dict(time=t,side=side) for t,side in sorted(trades)])

class Command(BaseModel):
    action: Literal["新規運用","保存","開始","一時停止","全決済停止"]
    settings: Settings | None = None

@app.post("/api/control")
def control(cmd: Command):
    with db.begin() as c:
        return c.scalar(text("insert into commands(data) values(cast(:v as jsonb)) returning id"),dict(v=cmd.model_dump_json()))

@app.get("/api/state")
def state():
    with db.connect() as c:
        return read(c)

@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    last = None
    try:
        while True:
            s = await asyncio.to_thread(state)
            if s != last:
                await socket.send_json(s)
                last = s
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass

@app.get("/api/history/{kind}")
def records(kind: str, run:int|None=None, before:int=9223372036854775807, limit:int=Query(100,ge=1,le=1000)):
    with db.connect() as c:
        rows=history(c,kind,run,limit,before)
        if kind=="decision":
            for r in rows:
                r.update(orders=[],fills=[])
                for k,t,data in c.execute(text("""select kind,ts,data from journal
                  where kind in ('order','fill') and run=:run and data->>'decision'=:key order by id"""),
                  dict(run=r["run"],key=str(r["started"]))):
                    r[k+"s"].append(dict(data,time=t))
                symbol=r.get("answer",{}).get("target")
                if symbol not in ("SOXL","SOXS"):
                    symbol=r["input"].get("symbol")
                if symbol:
                    price=D(r["input"]["quotes"][symbol]["bid"])
                    for n in (5,15):
                        end=(r["time"]//60+n)*60
                        after=c.scalar(text("select price from moves where symbol=:s and ts=:t"),dict(s=symbol,t=end))
                        if after:
                            r["after"+str(n)]=100*(after/price-1)
        return rows

@app.get("/api/performance")
def performance():
    result=[]
    with db.connect() as c:
        for start in history(c,"start",limit=None):
            run=start["run"]
            series=history(c,"equity",run,None)[::-1]
            trades=history(c,"trade",run,None)
            pnl=[float(t["profit"]) for t in trades]
            wins=[x for x in pnl if x>0]
            losses=sum(x for x in pnl if x<0)
            days={}
            peak=float(start["initial"])
            dd=0
            for p in series:
                value=float(p["value"])
                peak=max(value,peak)
                dd=max(dd,1-value/peak)
                p["dd"]=100*(value/peak-1)
                if p.get("closed"):
                    days[p["day"]]=value
            values=[float(start["initial"]),*days.values()]
            returns=[b/a-1 for a,b in zip(values,values[1:]) if a]
            groups={}
            for t in trades:
                for k in (t["symbol"],t["hour"]):
                    groups[k]=groups.get(k,0)+float(t["profit"])
            modes={}
            for p in series:
                modes[p["mode"]]=modes.get(p["mode"],0)+float(p["delta"])
            latest=series[-1] if series else {}
            result.append(dict(start=start,series=series,groups=groups,modes=modes,count=len(pnl),
                realized=latest.get("realized"),unrealized=latest.get("unrealized"),
                win=100*len(wins)/len(pnl) if pnl else None, factor=-sum(wins)/losses if losses else None,
                seconds=mean(t["seconds"] for t in trades) if trades else None,dd=100*dd,
                sharpe=mean(returns)/stdev(returns)*252**.5 if len(returns)>1 and stdev(returns) else None))
    return result
