from db import D
from market import local

def valid(q,t):
    return q and 0<=t-q["time"]<=5 and 0<D(q["bid"])<=D(q["ask"])

def equity(a):
    return D(a["cash"])+a["qty"]*D(a["bid"])

def protect(a):
    if not a["qty"]:
        return
    p=a["plan"]
    avg=D(a["avg"])
    a["take"]=avg*(1+D(p["take_profit_pct"])/100)
    trail=D(p["trailing_pct"])
    a["stop"]=max(avg*(1-D(p["stop_loss_pct"])/100),D(a["high"])*(1-trail/100) if trail else 0)

def cancel(a,log,reason):
    if a.get("order"):
        log("order",{**a["order"],"status":reason})
        a["order"]=None

def order(a,target,alloc,reason,ns,log,plan=None):
    if a.get("order") and a["order"]["reason"]!="AI":
        return
    cancel(a,log,reason)
    a["version"]+=1
    if target=="CASH" and not a["qty"]:
        return
    a["order"]=dict(target=target,allocation=alloc,reason=reason,after=ns,created=ns,
                    plan=plan,decision=a.get("decision") if reason=="AI" else None)
    log("order",{**a["order"],"status":"受付"})

def tick(a,q,t,ns,log,ready):
    s=q["symbol"]
    bid=D(q["bid"])
    if a["symbol"]==s:
        a.update(bid=bid,high=max(D(a["high"]),bid),low=min(D(a["low"]),bid))
        protect(a)
        if bid>=a["take"] or bid<=a["stop"]:
            order(a,"CASH",0,"利確" if bid>=a["take"] else "損切り",ns,log)
    o=a.get("order")
    if not o or q["received"]<=o["after"] or (o["reason"]=="AI" and not ready):
        return
    if s!=(a["symbol"] or o["target"]):
        return
    o["after"]=q["received"]
    cfg=a["settings"]
    slip=D(cfg["slip"])/10000
    fee=D(cfg["fee"])/100
    buy=D(q["ask"])*(1+slip)
    cap=equity(a)*D(cfg["cap"])/100
    n=a["qty"]
    if s!=o["target"]:
        goal=0
    else:
        goal=o.setdefault("goal",int(cap*D(o["allocation"])/100/buy))
    diff=goal-n
    if not diff:
        cancel(a,log,"目標数量到達")
        return
    cash=D(a["cash"])
    avg=D(a["avg"])
    profit=D(0)
    if diff>0:
        limit=min(int(cash/(buy*(1+fee))),int(cap/buy)-n)
        if limit<=0:
            cancel(a,log,"投入上限・余力")
            return
        size=min(diff,limit,q["an"])
        if size<=0:
            return
        price=buy
        if not n:
            a.update(symbol=s,entry=t,high=bid,low=bid,bid=bid,tradePnl=0)
        a.update(avg=(avg*n+price*size)/(n+size),plan=o["plan"],
                 basis=D(a["basis"])+price*size*(1+fee))
    else:
        size=-min(-diff,q["bn"])
        if not size:
            return
        price=bid*(1-slip)
        basis=D(a["basis"])
        cost=basis if -size==n else basis*(-size)/n
        profit=price*(-size)*(1-fee)-cost
        a.update(basis=basis-cost,realized=D(a["realized"])+profit,tradePnl=D(a["tradePnl"])+profit)
    charge=abs(size)*price*fee
    a.update(qty=n+size,cash=cash-price*size-charge,version=a["version"]+1)
    if not a["qty"]:
        pnl=a["tradePnl"]
        log("trade",dict(symbol=s,profit=pnl,seconds=t-a["entry"],hour=local(a["entry"]).strftime("%H時")))
        sign=1 if pnl>0 else -1 if pnl<0 else 0
        a.update(symbol=None,avg=0,entry=None,stop=None,take=None,plan=None,high=0,low=0,
                 streak=a["streak"]+sign if sign*a["streak"]>0 else sign,count=a["count"]+1)
    else:
        protect(a)
    fill=dict(symbol=s,side="買" if size>0 else "売",qty=abs(size),price=price,fee=charge,
              profit=profit,reason=o["reason"],quote=q["received"],order=o["created"],decision=o["decision"],
              cash=a["cash"],position=a["qty"])
    log("fill",fill)
    if a["qty"]==goal:
        if o["target"] not in (s,"CASH"):
            o["after"]=ns
        else:
            cancel(a,log,"完了")
