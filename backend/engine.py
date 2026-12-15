import os, time, threading, json
from concurrent.futures import ThreadPoolExecutor
import httpx
from db import *
import market as m
from paper import *
from ai import decide, market_input, MODEL

pool=ThreadPoolExecutor(5)
alerts=ThreadPoolExecutor(1)
notifications=False
failure=None
incidents={}
opend="OpenD 接続障害"
engine="異常停止・復旧待ち"
balance_error="残高不整合"

def incident(key,failed,t,notify,*,count=1,delay=0,reason=None):
    if not failed:
        old=incidents.pop(key,None)
        if old and old["sent"]:
            notify(f'🟢 復旧 {key}（障害時間 {t-old["start"]}秒）')
        return
    item=incidents.setdefault(key,dict(start=t,count=0,sent=False))
    item["count"]+=1
    elapsed=t-item["start"]
    if not item["sent"] and item["count"]>=count and elapsed>=delay:
        detail=f'（{count}回連続失敗）' if count>1 else f'（{elapsed}秒継続）' if delay else ""
        item["sent"]=notify(f'🔴 {reason or key}{detail}')

def send(message,run):
    try:
        r=httpx.post(os.environ["DISCORD_WEBHOOK"],json={"content":"【ペーパー取引】"+message},timeout=5)
        ok=r.is_success
    except Exception:
        ok=False
    try:
        with db.begin() as c:
            append(c,run,int(time.time()),"notification",dict(ok=ok))
    except Exception:
        pass

def append(c,run,t,kind,data):
    c.execute(text("insert into journal(run,ts,kind,data) values(:r,:t,:k,cast(:d as jsonb))"),
              dict(r=run,t=t,k=kind,d=encode(data)))

def new(cfg,t):
    initial=D(cfg["yen"])/D(cfg["rate"])
    return dict(run=time.time_ns()//1000,settings=cfg,initial=initial,cash=initial,qty=0,symbol=None,
                avg=0,bid=0,basis=0,status="停止",version=0,realized=0,cost=0,known=True,peak=initial,
                base=initial,count=0,streak=0,next=t,marked=initial)

def run(c):
    global notifications, failure
    with c.begin():
        state=read(c)
        a=state.get("account")
        if a:
            notifications=a["settings"]["notify"]
            fills=history(c,"fill",a["run"],None)
            balance=D(a["initial"])
            position=0
            for f in reversed(fills):
                size=f["qty"]*(1 if f["side"]=="買" else -1)
                balance-=D(f["price"])*size
                balance-=D(f["fee"])
                position+=size
            if position!=a["qty"] or balance!=D(a["cash"]):
                raise RuntimeError(balance_error)
    state.update(quotes={},ready=False)
    restart=time.time_ns()
    jobs={}
    last={}
    pending=None
    retry={}
    first=True
    while True:
        time.sleep(.2)
        ns=time.time_ns()
        t=ns//10**9
        day=local(t).date().isoformat()
        op,cl=m.session(day)
        active=op<=t<cl
        collect=op-19800<=t<cl
        notices=[]
        checks=[]
        dirty=state.get("time")!=t or first
        with c.begin():
            def log(kind,data):
                nonlocal dirty
                dirty=True
                append(c,a["run"] if a else 0,t,kind,data)
                if kind=="fill":
                    state["fills"]=[dict(data,time=t),*state.get("fills",[])][:5]
                    notify(f'{data["reason"]} {data["symbol"]} {data["side"]} {data["qty"]}株 @ ${data["price"]:.2f} 実現 ${data["profit"]:+.2f}')
                if kind=="error":
                    state["error"]=dict(data,time=t)

            def notify(label):
                if a and a["settings"]["notify"]:
                    value=equity(a)
                    pnl=value-D(a["initial"])
                    notices.append((f'{label} ｜ 資産 ${value:.2f} {a["symbol"] or "現金"} {a["qty"]}株 損益 ${pnl:+.2f} ({100*pnl/D(a["initial"]):+.2f}%)',a["run"]))
                    return True
                return False

            def fault(msg,immediate=True):
                if t>=retry.get(msg,0):
                    log("error",dict(message=msg))
                    if immediate:
                        notify(msg)
                    retry[msg]=t+300

            if failure:
                fault(failure,False)

            offline=m.disconnected.is_set()
            if offline:
                fault(opend,False)
            while not m.faults.empty():
                fault(m.faults.get())
            for kind,func in (("news",m.headlines),("events",m.events)):
                if kind in jobs and jobs[kind].done():
                    label="ニュース取得障害" if kind=="news" else "経済予定取得障害"
                    try:
                        data=jobs.pop(kind).result()
                        if kind=="news":
                            news=[e for e in state.get(kind,[]) if e["published"]>=t-86400]
                            for e in data:
                                if t-86400<=e["published"]<=t and not any(any(x[k]==e[k] for k in ("source","url","title")) for x in news):
                                    news.append(dict(e,seen=t))
                            data=sorted(news,key=lambda e:e["published"],reverse=True)
                        state[kind]=data
                        state[kind+"Time"]=t
                    except Exception as exc:
                        if (kind=="events" and isinstance(exc,httpx.HTTPStatusError)
                                and exc.response.status_code==403
                                and "You don't have access to this resource" in exc.response.text):
                            incidents.pop(label,None)
                            continue
                        fault(label,False)
                        checks.append((label,True,2,None))
                    else:
                        checks.append((label,False,2,None))
                if collect and kind not in jobs and t>=last.get(kind,0):
                    jobs[kind]=pool.submit(func,t)
                    last[kind]=t+600
            if dirty:
                state["market"]=m.summary(t)
                state["time"]=t
                for key,data in list(m.frames.items()):
                    if data and data[-1]["time"]!=last.get(key):
                        c.execute(text("""insert into snapshot values(:i,cast(:v as jsonb))
                          on conflict(id) do update set data=excluded.data"""),
                          dict(i=100*m.symbols.index(key[0])+(90 if key[1]=="D" else int(key[1]))+10,v=encode(data)))
                        last[key]=data[-1]["time"]
                        if key[1]=="1" and key[0] in m.symbols[:2]:
                            c.execute(text("insert into moves values(:s,:t,:p) on conflict do nothing"),
                                [dict(s=key[0],t=b["time"],p=b["close"]) for b in data[-16:]])
            qs=state["quotes"]
            updates=[]
            while not m.quotes.empty():
                q=m.quotes.get()
                if q["received"]<restart or not collect:
                    continue
                q["spread"]=D(q["ask"])-D(q["bid"])
                qs[q["symbol"]]=q
                updates.append(q)
            live=all(valid(qs.get(s),t) for s in m.symbols[:2])
            bars=all(not state["market"][s]["delayed"] and state["market"][s]["last"]["1"]["time"]==t//60*60-60
                     for s in m.symbols[:2]) and t>=op+60
            trading=active and t<cl-900 and not offline
            ready=trading and live and bars and bool(os.getenv("OPENAI_API_KEY"))
            state.update(ready=bool(ready),close=cl,phase="通常" if active else "プレ" if collect else "時間外")
            if a:
                if first:
                    if a.get("order") and a["order"]["reason"]=="AI":
                        cancel(a,log,"再起動")
                    if a.get("inflight"):
                        a["known"]=False
                        log("decision",dict(a.pop("inflight"),reason="再起動で中断"))
                if a.get("day") and a.get("closed")!=a["day"] and t>=m.session(a["day"])[1]:
                    a["closed"]=a["day"]
                    if a["qty"]:
                        order(a,"CASH",0,"未決済",ns,log)
                        fault("引け時点で未決済")
                    notify("取引終了・日次レポート 当日損益 $%.2f / %d取引"%(equity(a)-D(a["base"]),a["count"]))
                    dirty=True
                if a.get("day")!=day and active:
                    if a["qty"]:
                        order(a,"CASH",0,"未決済",ns,log)
                    a.update(day=day,base=equity(a),peak=equity(a),count=0,streak=0,drawdown=0)
                if active and a.get("opened")!=day:
                    a["opened"]=day
                    notify("取引開始")
            cmd=c.execute(text("select id,data from commands order by id limit 1 for update")).first()
            if cmd:
                i,d=cmd
                action=d["action"]
                cfg=d.get("settings")
                result="操作できません"
                if action=="新規運用" and cfg and not pending and (not a or (not a["qty"] and a["status"]=="停止")):
                    a=new(cfg,t)
                    state.update(account=a,fills=[],decisions=[])
                    log("start",dict(initial=a["initial"],settings=cfg))
                    result=""
                elif a:
                    if action=="保存" and cfg and a["status"]!="稼働中" and all(D(cfg[k])==D(a["settings"][k]) for k in ("yen","rate")):
                        a.update(settings=cfg,next=t)
                        log("settings",cfg)
                        result=""
                    if action=="開始" and a["status"] in ("停止","一時停止"):
                        a["status"]="待機中"
                        result=""
                    if action=="一時停止" and a["status"]!="未決済":
                        if a.get("order") and a["order"]["reason"]=="AI":
                            cancel(a,log,action)
                        a["status"]="一時停止"
                        result=""
                    if action=="全決済停止":
                        order(a,"CASH",0,action,ns,log)
                        a["status"]="未決済" if a["qty"] else "停止"
                        result=""
                    a["version"]+=1
                state.update(ack=i,message=result)
                c.execute(text("delete from commands where id=:i"),dict(i=i))
                dirty=True
            if a:
                if ready and a["status"]=="待機中":
                    a.update(status="稼働中",next=t)
                    notify("稼働開始")
                    dirty=True
                o=a.get("order")
                if o and o["reason"]=="AI" and (not trading or ns-o["created"]>=30*10**9):
                    cancel(a,log,"期限切れ" if trading else "市場・データ制限")
                if active and t>=cl-900 and a["qty"]:
                    order(a,"CASH",0,"引け前決済",ns,log)
                if active and not live and a["status"]=="稼働中":
                    fault("気配遅延・新規判断待機")
                for q in updates:
                    if active and valid(q,t) and q["received"]>=op*10**9:
                        tick(a,q,t,ns,log,trading)
                if a["status"]=="未決済" and not a["qty"]:
                    a["status"]="停止"
                    notify("全決済停止完了")
                v=equity(a)
                peak=max(D(a["peak"]),v)
                a.update(value=v,peak=peak,unrealized=v-D(a["cash"])-D(a["basis"]),
                         drawdown=max(D(a.get("drawdown",0)),100*(1-v/peak)))
                cfg=a["settings"]
                notifications=cfg["notify"]
                variable=cfg["mode"]=="可変"
                can=ready and a["status"]=="稼働中" and not a.get("order")
                if pending and pending.done():
                    record=a.pop("inflight")
                    elapsed=time.time()-record["started"]
                    reason="API障害"
                    p={}
                    usage=None
                    try:
                        p,ok,usage=pending.result()
                        unchanged=trading and a["status"]=="稼働中" and not a.get("order") and record["version"]==a["version"]
                        reason="回答不正" if not ok else "タイムアウト" if elapsed>25 else "状態変更" if not unchanged else ""
                    except Exception:
                        pass
                    try:
                        a["cost"]=D(a["cost"])+sum(D(os.environ[k+"_PER_M"])*usage[k.lower()+"_tokens"] for k in ("INPUT","OUTPUT"))/1000000
                    except Exception:
                        a["known"]=False
                    if not reason:
                        a["decision"]=record["started"]
                        if a["symbol"]==p["target"]:
                            a["plan"]=p
                            protect(a)
                        if p["allocation"]!="維持":
                            order(a,p["target"],p["allocation"],"AI",time.time_ns(),log,p)
                    elif reason!="状態変更":
                        fault(reason,False)
                    checks.append(("AI API",reason not in ("","状態変更"),3,reason))
                    outcome=reason or ("見送り" if p["target"]=="CASH" and not a["qty"] else "採用")
                    record.update(answer=p,usage=usage,seconds=elapsed,reason=outcome)
                    log("decision",record)
                    state["decisions"]=[dict(answer=p,time=t,reason=record["reason"]),*state.get("decisions",[])][:5]
                    a["next"]=t+(60 if reason else int(p["next_check_seconds"])) if variable else t//60*60+60
                    pending=None
                if can and not pending and t>=a["next"] and (variable or a.get("minute")!=t//60):
                    changes=[x["change"] for s,x in state["market"].items() if s not in m.symbols[:2] and not x["delayed"] and x["change"]!=None]
                    data=dict(**{k:a.get(k) for k in ("initial","value","cash","symbol","qty","avg","high","low",
                                                    "realized","unrealized","take","stop","drawdown","count","streak")},
                        settings={k:cfg[k] for k in ("cap","fee","slip","mode")},
                        time=t,market=market_input(state["market"],m.symbols[:2]),
                        quotes={s:{k:qs[s][k] for k in ("bid","ask","bn","an","time")} for s in m.symbols[:2]},
                        remaining=cl-t,
                        held=t-a["entry"] if a["qty"] else 0,breadth=sum(x>0 for x in changes)/len(changes) if changes else None,
                        news=[{k:e[k] for k in ("title","published","seen") if k in e}
                              for e in state.get("news",[]) if t-86400<=e["published"]<=t][:10],
                        events=[e for e in state.get("events",[]) if e["day"]==day],
                        decisions=state.get("decisions",[]),
                        fills=[{k:f[k] for k in ("time","symbol","side","qty","price","fee","profit","reason")}
                               for f in state.get("fills",[])])
                    a.update(minute=t//60,inflight=dict(input=data,started=time.time(),version=a["version"],model=MODEL,prompt=2))
                    pending=pool.submit(decide,data)
                    dirty=True
                closed=a.get("closed")==a.get("day") and bool(a.get("day"))
                marker=[t//60 if active else 0,a.get("closed"),a["qty"],str(a["cost"]),a["known"]]
                if marker!=a.get("marker"):
                    log("equity",dict(value=v,day=a.get("day",day),closed=closed,mode=cfg["mode"],
                        realized=a["realized"],unrealized=a["unrealized"],
                        delta=v-D(a["marked"]),cost=a["cost"] if a["known"] else None))
                    a.update(marker=marker,marked=v)
            if dirty:
                c.execute(text("insert into snapshot values(1,cast(:v as jsonb)) on conflict(id) do update set data=excluded.data"),dict(v=encode(state)))
        if failure:
            incident(engine,False,t,notify)
            incident(balance_error,False,t,notify)
            failure=None
        incident(opend,offline,t,notify,delay=300)
        for key,failed,count,reason in checks:
            incident(key,failed,t,notify,count=count,reason=reason)
        for args in notices:
            alerts.submit(send,*args)
        first=False

if __name__=="__main__":
    started=False
    while True:
        try:
            init()
            with db.connect() as c:
                if not c.scalar(text("select pg_try_advisory_lock(42)")):
                    raise SystemExit()
                c.commit()
                if not started:
                    threading.Thread(target=m.collect,daemon=True).start()
                    started=True
                try:
                    run(c)
                finally:
                    c.invalidate()
        except Exception as exc:
            failure=balance_error if str(exc)==balance_error else engine
            print("エンジン停止",type(exc).__name__,flush=True)
            def notify_stop(label):
                if os.getenv("DISCORD_WEBHOOK") and notifications:
                    alerts.submit(send,label,0)
                    return True
                return False
            incident(failure,True,int(time.time()),notify_stop,delay=0 if failure==balance_error else 60)
            time.sleep(30)
