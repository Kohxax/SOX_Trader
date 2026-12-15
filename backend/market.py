import os, time, threading, queue, json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd
import exchange_calendars as xc
import httpx, feedparser
import ta
from functools import lru_cache

ET=ZoneInfo("America/New_York")
calendar=xc.get_calendar("XNYS")
symbols="SOXL SOXS SOXX SMH QQQ SPY NVDA AMD AVGO TSM MU ASML INTC".split()
quotes=queue.Queue()
frames={}
faults=queue.Queue()
disconnected=threading.Event()

def local(t):
    return datetime.fromtimestamp(t,ET)

@lru_cache(64)
def session(day):
    if calendar.is_session(day):
        return tuple(int(x.timestamp()) for x in (calendar.session_open(day),calendar.session_close(day)))
    return 0,0

def stamp(s):
    return int(datetime.fromisoformat(s).replace(tzinfo=ET).timestamp())

def metrics(df):
    c,h,l,v=(df[k] for k in ("close","high","low","volume"))
    cols={f"ema{n}":ta.trend.ema_indicator(c,n) for n in (9,21,50,200)}
    m=ta.trend.MACD(c)
    b=ta.volatility.BollingerBands(c)
    cols.update(rsi=ta.momentum.rsi(c),macd=m.macd(),signal=m.macd_signal(),
                upper=b.bollinger_hband(),lower=b.bollinger_lband(),relative=v/v.shift().rolling(20).mean())
    if len(c)>=14:
        cols["atr"]=ta.volatility.average_true_range(h,l,c).where(c.index.to_series().rank()>=14)
    if len(c)>=28:
        cols["adx"]=ta.trend.adx(h,l,c).where(c.index.to_series().rank()>=28)
    return json.loads(df.assign(**cols).to_json(orient="records"))

def bars(ctx,code,kind,seconds,now):
    import moomoo as mm
    rc,df=ctx.get_cur_kline("US."+code, 500, kind)
    if rc!=mm.RET_OK or df.empty:
        raise ValueError()
    df=df.copy()
    df["time"]=df.time_key.map(stamp)
    if seconds==86400:
        end=df.time_key.map(lambda s:session(s[:10])[1])
        df=df[(end>0)&(end<=now)]
    else:
        df=df[df.time+seconds<=now]
    df=df.sort_values("time").reset_index(drop=True)
    df=df[["time","open","high","low","close","volume"]]
    if df.empty:
        return []
    if seconds==60:
        op,cl=session(local(now).date().isoformat())
        regular=df[(df.time>=op)&(df.time<cl)]
        df["vwap"]=(regular[["high","low","close"]].mean(axis=1)*regular.volume).cumsum()/regular.volume.cumsum()
    return metrics(df)

def collect():
    import moomoo as mm
    class Book(mm.OrderBookHandlerBase):
        def on_recv_rsp(self,rsp):
            rc,d=super().on_recv_rsp(rsp)
            if rc==mm.RET_OK:
                try:
                    bid,bn=d["Bid"][0][:2]
                    ask,an=d["Ask"][0][:2]
                    quotes.put(dict(symbol=d["code"][3:],bid=str(bid),ask=str(ask),bn=int(bn),an=int(an),
                                    time=min(stamp(d["svr_recv_time_bid"]),stamp(d["svr_recv_time_ask"])),
                                    received=time.time_ns()))
                except Exception:
                    faults.put("気配欠損")
            return rc,d
    kinds={"1":mm.SubType.K_1M,"5":mm.SubType.K_5M,"15":mm.SubType.K_15M,
           "60":mm.SubType.K_60M,"D":mm.SubType.K_DAY}
    while True:
        ctx=None
        try:
            if not os.getenv("OPEND_HOST"):
                return
            ctx=mm.OpenQuoteContext(host=os.environ["OPEND_HOST"],port=11111)
            ctx.set_handler(Book())
            for group,types in [(symbols[:2],[mm.SubType.ORDER_BOOK]),(symbols[:2],list(kinds.values())),(symbols[2:],list(kinds.values()))]:
                if ctx.subscribe(["US."+s for s in group],types,extended_time=types!=[mm.SubType.ORDER_BOOK])[0]!=mm.RET_OK:
                    if len(group)==2:
                        raise ValueError()
                    for s in group:
                        ctx.subscribe(["US."+s],[kinds["1"],kinds["D"]],extended_time=True)
            disconnected.clear()
            while True:
                now=int(time.time())
                op,cl=session(local(now).date().isoformat())
                if op-19800<=now<cl+60:
                    for k,kind in kinds.items():
                        for s in symbols:
                            try:
                                data=bars(ctx,s,kind,86400 if k=="D" else int(k)*60,now)
                                frames[s,k]=data
                            except Exception:
                                if k=="1" and s in symbols[:2]:
                                    faults.put("足取得失敗")
                time.sleep(max(2,61-time.time()%60))
        except Exception:
            disconnected.set()
            time.sleep(15)
        finally:
            if ctx:
                ctx.close()

def summary(now):
    op,_=session(local(now).date().isoformat())
    result={}
    for s in symbols:
        recent=frames.get((s,"1"),[])
        days=frames.get((s,"D"),[])
        prev=days[-1] if days else {}
        pre=[b for b in recent if op-19800<=b["time"]<op]
        regular=[b for b in recent if b["time"]>=op]
        close=prev.get("close")
        result[s]=dict(last={k:(frames.get((s,k)) or [None])[-1] for k in ("1","5","15","60","D")},
            previous=prev, delayed=not recent or now-recent[-1]["time"]>=120,
            change=100*(recent[-1]["close"]/close-1) if recent and close else None,
            gap=100*(regular[0]["open"]/close-1) if regular and close else None,
            preHigh=max(b["high"] for b in pre) if pre else None,
            preLow=min(b["low"] for b in pre) if pre else None,
            preVolume=sum(b["volume"] for b in pre) if pre else None)
    return result

def headlines(now):
    url="https://news.google.com/rss/search"
    query='(semiconductor OR Nvidia OR "AI investment" OR "export controls" OR Taiwan OR FOMC OR CPI OR PPI OR payrolls OR "chip earnings") when:1d'
    response=httpx.get(url,params=dict(q=query,hl="en-US",gl="US",ceid="US:en"),timeout=10)
    response.raise_for_status()
    import calendar as cal
    news=[]
    for e in feedparser.parse(response.content).entries:
        if e.get("published_parsed"):
            news.append(dict(source=e.get("id",e.link),url=e.link,title=e.title,published=cal.timegm(e.published_parsed)))
    return news

def events(now):
    day=local(now).date().isoformat()
    response=httpx.get("https://finnhub.io/api/v1/calendar/economic",headers={"X-Finnhub-Token":os.environ["FINNHUB_KEY"]},
                       params={"from":day,"to":day},timeout=10)
    response.raise_for_status()
    return [dict(title=e["event"],scheduled=e["time"],day=day) for e in response.json()["economicCalendar"] if e["country"]=="US"]
