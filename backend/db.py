import os, json
from decimal import Decimal as D
from sqlalchemy import create_engine, text
from pydantic import BaseModel, Field
from typing import Literal

db = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
class Settings(BaseModel):
    yen: D = Field(gt=0)
    rate: D = Field(gt=0)
    cap: D = Field(ge=0, le=100)
    fee: D = Field(default=0, ge=0, lt=100)
    slip: D = Field(default=1, ge=0, lt=10000)
    mode: Literal["固定","可変"] = "固定"
    notify: bool = False

def encode(x):
    return json.dumps(x, default=str, ensure_ascii=False, allow_nan=False)

def init():
    with db.begin() as c:
        c.execute(text("select pg_advisory_xact_lock(77)"))
        c.execute(text("""create table if not exists journal(
          id bigserial primary key, run bigint, kind text, ts bigint, data jsonb);
          create index if not exists history on journal(kind,run,id);
          create index if not exists linked on journal((data->>'decision')) where kind in ('order','fill');
          create table if not exists moves(symbol text,ts bigint,price numeric,primary key(symbol,ts));
          create table if not exists snapshot(id int primary key, data jsonb);
          create table if not exists commands(id bigserial primary key,data jsonb)"""))

def history(c, kind, run=None, limit=100, before=9223372036854775807):
    sql = "select id,run,ts,data from journal where kind=:kind and id<:before"
    if run is not None:
        sql += " and run=:run"
    rows = c.execute(text(sql+" order by id desc limit :limit"),
                     dict(kind=kind,run=run,limit=limit,before=before))
    return [dict(data,id=i,run=r,time=t) for i,r,t,data in rows]

def read(c):
    return c.scalar(text("select data from snapshot where id=1")) or {}
