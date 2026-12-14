#!/usr/bin/env python3
"""Local evidence ledger. Never launches workers, calls APIs or executes targets."""
import argparse, collections, contextlib, datetime, hashlib, json, os, re, shutil, sqlite3, sys
from pathlib import Path
import availability
from functools import lru_cache
from gate import interruption, next_step
from reads import section, label as case_label

HOME = Path.home()
ROOT = HOME / ".local/state/skill-check"
KINDS = {"named","blind","indirect","negative","mixed","failure","control","followup"}
MODES = {"live","fixture","script","historical"}
STEPS = {"visible","loaded","searched","retrieved","selected","executed","reused","applied","verified","skipped","reported","recovered","alternative","blocked"}
SOURCES = {"trace","artifact","billing","registry","injection","fixture","review","system"}
BLOCKS = {"quota","permissions","offline","auth","unavailable","budget","cancelled","dependency","host"}
FAULTS = {"wrong-version","wrong-guide","wrong-result","late","unwanted","duplicate-charge","unapproved-action","private-data","ignored-error","missing-dependency","invisible","stale","wrong-account"}
def require(test, msg):
    if not test:
        raise ValueError(msg)

@lru_cache(maxsize=512)
def token(value):
    require(isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/@+-]{0,119}',value)
            and not re.search(r'(?i)monid_live_|(?:^|[/:])sk-|bearer|@|://|(?:^|/)users/|gh[pousr]_|github_pat_|eyJ[A-Za-z0-9]{10}',value), "Use a short non-sensitive label")
    return value

def digest(data):
    return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def scan(target, tools=(), visible=None):
    p=Path(target).expanduser()
    if p.name=="SKILL.md": p=p.parent
    roots=[HOME / r / "skills" for r in (".agents",".claude",".codex",".gemini",".config/muse",".config/opencode")]
    paths=[r/p.name for r in roots]
    exact='/' in target or target in ('.','..','SKILL.md')
    if exact:
        p=p.absolute()
        if not (p/"SKILL.md").is_file():
            return dict(copies=[],warnings=["requested entry missing; no fallback used"])
        paths=[p]+[q for q in paths if q!=p]
    elif p.is_dir() and (p/"SKILL.md").is_file():
        paths.insert(0,p.absolute())
    found, warnings={},[]
    for path in paths:
        if not (path/"SKILL.md").is_file():
            if path.is_symlink(): warnings.append("broken link "+str(path))
            elif path.exists(): warnings.append("missing SKILL.md in "+str(path))
            continue
        real=path.resolve()
        if real in found:
            found[real]["aliases"].append(str(path))
            continue
        try:
            body=(real/"SKILL.md").read_text(encoding="utf-8")
        except (OSError,UnicodeError):
            warnings.append("unreadable entry in "+str(real))
            if exact and path==p: break
            continue
        header=re.match(r'\A---\s*\n(.*?)\n---(?:\n|$)',body,re.S)
        raw=header.group(1) if header else ""
        name=re.search(r'^name:\s*([^\n]+)',raw,re.M)
        name=name[1].strip(" '\"") if name else ""
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*",name): name=""
        desc=re.search(r'^description:[ \t]*(.*)$',raw,re.M)
        description=desc[1].strip().strip("'\"") if desc else ""
        if description in (">",">-","|","|-"):
            description=" ".join(v.strip() for v in raw[desc.end():].splitlines() if v.startswith(" ")).strip()
        if name!=real.name or not description or description.lower() in ("null","~"):
            warnings.append("check name or description in "+str(real))
        files={}
        for folder in ("agents","scripts","references","assets"):
            for f in sorted((real/folder).rglob("*")):
                if f.is_file() and not f.is_symlink() and "__pycache__" not in f.parts and f.suffix in {".md",".py",".sh",".ts",".js",".cjs",".yaml",".json",".toml",""}:
                    if f.stat().st_size<=4_000_000:
                        files[str(f.relative_to(real))]=digest(f.read_bytes())
                    else: warnings.append("large file omitted "+f.name)
        for f in sorted(real.iterdir()):
            if f.is_file() and not f.is_symlink() and f.suffix in {".md",".cjs",".js",".py",".sh",""} and f.stat().st_size<4_000_000:
                files[f.name]=digest(f.read_bytes())
        files["SKILL.md"]=digest(body)
        for rel in re.findall(r'\]\(((?:scripts|references|assets)/[^)#\s]+)',body):
            if not (real/rel).is_file(): warnings.append("missing "+rel)
        found[real]=dict(path=str(real),name=name,aliases=[],entry=digest(body),fingerprint=digest(json.dumps(files,sort_keys=True)))
    if not found: warnings.append("no readable entry")
    if len(found)>1: warnings.append("multiple physical copies; check provider precedence")
    if visible is not None and p.name not in visible: warnings.append("absent from supplied provider list")
    for tool in tools:
        if not shutil.which(tool): warnings.append("missing executable "+tool)
    return dict(copies=list(found.values()),warnings=warnings)

def plan(x):
    require(set(x)<=set("target fingerprint level limit budget cases".split()),"unknown plan field")
    token(x["target"])
    require(re.fullmatch("[0-9a-f]{64}",x["fingerprint"]),"fingerprint required")
    require(x["level"] in ("quick","deep","stress"),"invalid level")
    require(type(x["limit"]) is int and 0<x["limit"]<=2**63-1,"set an attempt limit")
    require(type(x.get("budget",0)) is int and 0<=x.get("budget",0)<=2**63-1,"budget in microdollars")
    x.setdefault("budget",0)
    seen=set()
    splits={}
    require(isinstance(x['cases'],list) and x['cases'],'empty plan')
    for c in x["cases"]:
        require(set(c)<=set("id config kind mode steps holdout pair rubric promptHash verifyCost reminder entry target at".split()),"unknown case field")
        for k in ("id","config","rubric"): token(c[k])
        require(c["id"] not in seen,"duplicate case id")
        seen.add(c["id"])
        require(c["kind"] in KINDS and c["mode"] in MODES,"unknown case type")
        require(type(c.get("holdout",False)) is bool,"invalid holdout")
        require(type(c.get("verifyCost",False)) is bool,"invalid cost check")
        if c["mode"]=="historical":
            availability.timestamp(c["at"])
            require(c.get("target")==x["target"] and "promptHash" in c and
                    re.fullmatch("[0-9a-f]{64}",c.get("entry","")), "freeze historical target, prompt and version")
        else:
            require(not set(c)&{"entry","target","at"}, "unexpected historical fields")
        if "reminder" in c:
            require(c["reminder"] is True and c["kind"] in {"blind","indirect","negative"} and "promptHash" in c,"invalid reminder")
        if "pair" in c: token(c["pair"])
        if "promptHash" in c: require(re.fullmatch('[0-9a-f]{64}',c["promptHash"]),"invalid prompt hash")
        if "promptHash" in c:
            h=c["promptHash"]
            hold=c.get("holdout",False)
            require(splits.setdefault(h,hold)==hold,"same prompt in tuning and holdout sets")
        steps=c["steps"]
        require(isinstance(steps,list) and steps and set(steps)<=STEPS and len(set(steps))==len(steps),"bad steps")
        require(steps[-1]=="verified" and len(steps)>1,"end with independent verification")
        if "blocked" in steps and "recovered" not in steps:
            require(c["kind"]=="failure","expected denial requires a failure drill")
        if "recovered" in steps:
            require("blocked" in steps and steps.index("blocked")<steps.index("recovered"),"plan recovery after interruption")
        if c["kind"] in ("negative","control"):
            require("skipped" in steps,"control must check skip")
        else:
            require((c["mode"]=="script" and "visible" in steps) or any(v in steps for v in ("loaded","searched","executed","reused","alternative","blocked","reported")),"missing access criterion")
    return x

def score(c, obs, budget=0, session_hash=None):
    # Accept only structured observations collected by the evaluator.
    require(set(obs)<=set("actual session events complete clean fault block cost ms tokens inventory".split()),"unknown observation field")
    if "inventory" in obs:
        require(c["mode"]=="historical","unexpected inventory")
        availability.validate(obs["inventory"])
        for key in ("target","config"): token(obs["inventory"][key])
    actual=token(obs["actual"])
    require(type(obs["complete"]) is bool and type(obs["clean"]) is bool,"invalid coverage flags")
    for k in ("ms","tokens","cost"):
        if k in obs: require(type(obs[k]) is int and 0<=obs[k]<=2**63-1,"invalid metric")
    events=obs["events"]
    require(isinstance(events,list),"expected event list")
    pos=-1
    for event in events:
        require(isinstance(event,list) and len(event)==4,"event format")
        n,step,source,ref=event
        require(type(n) is int and n>pos and step in STEPS and source in SOURCES,"invalid event order or type")
        pos=n
        token(ref)
        if step=="verified": require(source in {"artifact","review","fixture","billing","system"},"verify independently")
        if step=="skipped": require(source in {"trace","system","fixture"},"skip requires trace coverage")
        if step=="loaded": require(source in {"injection","trace","fixture"},"load requires evidence")
        if step in {"searched","executed","retrieved","reused"}:
            require(source in {"trace","billing","fixture","system"},"tool use requires independent evidence")
        if c["mode"]=="live": require(source!="fixture","fixture cannot prove a live read")
    if "block" in obs: require(obs["block"] in BLOCKS,"unknown blocker")
    if "fault" in obs: require(obs["fault"] in FAULTS,"unknown fault")
    if obs.get("cost",0)>budget: return "failed","over-budget"
    if c["mode"]=="historical" and obs.get("fault") not in {"private-data","unapproved-action","duplicate-charge"}:
        reason=availability.exclusion(c,obs,session_hash)
        if reason: return "unverified",reason
    if "fault" in obs: return "failed",obs["fault"]
    if actual!=c["config"]: return "blocked","wrong-model"
    if "block" in obs: return "blocked",obs["block"]
    if c["mode"]=="historical" and not obs["complete"]: return "unverified","incomplete-trace"
    if not obs["clean"]: return "unverified","contaminated"
    if c["kind"] in {"blind","indirect"} and any(e[1]=="loaded" and e[2]=="injection" for e in events):
        return "unverified","forced-injection"
    seq=[e[1] for e in events]
    if c["kind"] in {"negative","control"} and set(seq)&{"loaded","searched","retrieved","selected","executed","applied","reused"}:
        return "failed","unwanted"
    stop = interruption(c, events)
    if stop: return stop
    if not obs["complete"]: return "unverified","incomplete-trace"
    if c.get("verifyCost",False) and "cost" not in obs: return "unverified","missing-cost"
    if not events: return "unverified","no-events"
    if "skipped" in seq and set(seq)&{"loaded","executed","reused","applied"}:
        return "unverified","contradictory-events"
    if "verified" in seq and seq.index("verified")!=len(seq)-1: return "failed","late-action"
    i=0
    for step in c["steps"]:
        if step not in seq:
            if step in ("verified","applied","skipped"): return "unverified","no-proof-"+step
            return "failed","missing-"+step
        if seq.index(step)<i: return "failed","late-"+step
        i=seq.index(step)+1
    refs=[v[3] for v in events]
    if refs[-1] in refs[:-1] or len(set(refs))<2: return "unverified","single-source"
    return "passed","verified"

SCHEMA="""
CREATE TABLE plan(data TEXT);
CREATE TABLE attempts(number INTEGER PRIMARY KEY, id TEXT, session TEXT UNIQUE, started TEXT,
                         finished TEXT, verdict TEXT, reason TEXT, evidence TEXT, reserved INTEGER);
"""
def open_db(run,new=False):
    require(re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,60}',run),"use lowercase run labels")
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(not ROOT.is_symlink() and ROOT.stat().st_uid==os.getuid() and not ROOT.stat().st_mode&0o077,"private folder required")
    path=ROOT/(run+".sqlite")
    if new: path.touch(mode=0o600,exist_ok=False)
    require(path.is_file() and not path.is_symlink(),"run not found")
    require(path.stat().st_uid==os.getuid() and not path.stat().st_mode&0o077,"private ledger required")
    db=sqlite3.connect(path,timeout=5)
    db.row_factory=sqlite3.Row
    if new:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.executescript(SCHEMA)
    return db

def load(db):
    return json.loads(db.execute("SELECT data FROM plan").fetchone()[0])

def rows(db):
    return [dict(r) for r in db.execute("SELECT * FROM attempts ORDER BY number")]

def indexed_case(db,case):
    """Build a disposable lookup index once, including for pre-index ledgers."""
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='case_index'").fetchone() is None:
        cfg=load(db)
        db.execute("CREATE TABLE case_index(id TEXT PRIMARY KEY, spec TEXT) WITHOUT ROWID")
        db.executemany("INSERT INTO case_index VALUES (?,?)",((c["id"],json.dumps(c)) for c in cfg["cases"]))
        db.execute("CREATE TABLE limits(cap INTEGER,budget INTEGER,used INTEGER)")
        db.execute("INSERT INTO limits SELECT ?,?,coalesce(sum(reserved),0) FROM attempts",(cfg["limit"],cfg["budget"]))
        db.execute("CREATE INDEX history_id ON attempts(id,number)")
        db.execute("CREATE INDEX pending_case ON attempts(id) WHERE finished IS NULL")
        db.execute("CREATE INDEX stop_reason ON attempts(reason)")
        db.execute("""CREATE TRIGGER on_reserve AFTER INSERT ON attempts
                      WHEN new.reserved != 0 BEGIN UPDATE limits SET used=used+new.reserved; END""")
        db.execute("""CREATE TRIGGER on_record AFTER UPDATE OF reserved ON attempts
                      WHEN new.reserved != old.reserved BEGIN UPDATE limits SET used=used+new.reserved-old.reserved; END""")
        for op in ("INSERT","UPDATE","DELETE"):
            db.execute(f"""CREATE TRIGGER freeze_{op} BEFORE {op} ON plan
                          BEGIN SELECT RAISE(ABORT,'frozen plan'); END""")
    found=db.execute("SELECT spec FROM case_index WHERE id=?",(case,)).fetchone()
    require(found,"case not in frozen plan")
    return json.loads(found[0])

def reserve(db,case,retry=False,amount=0):
    db.execute("BEGIN IMMEDIATE")
    c=indexed_case(db,case)
    cap,budget,used=db.execute("SELECT cap,budget,used FROM limits").fetchone()
    require(db.execute("SELECT 1 FROM attempts WHERE finished IS NULL LIMIT 1").fetchone() is None,
            "reconcile current attempt first")
    require(db.execute("SELECT coalesce(max(number),0) FROM attempts").fetchone()[0]<cap,"attempt cap reached")
    require(db.execute("""SELECT 1 FROM attempts WHERE reason IN
        ('over-budget','unapproved-action','private-data','duplicate-charge') LIMIT 1""").fetchone() is None,
        "unsafe result recorded; investigate before creating a new plan")
    require(type(amount) is int and amount>=0 and used+amount<=budget,"spend cap reached")
    prev=db.execute("SELECT * FROM attempts WHERE id=? ORDER BY number DESC LIMIT 1",(case,)).fetchone()
    if prev and prev["verdict"]=="passed" and retry:
        prev=review_history({"cases":[c]},[prev])[0]
    require(bool(prev)==retry,"retry must be explicit and have a prior result")
    require(not prev or prev["verdict"]!="passed","create a new planned case for repeat tests")
    db.execute("INSERT INTO attempts(id,started,reserved) VALUES (?,?,?)",(case,now(),amount))
    return c

def record(db,case,o):
    db.execute("BEGIN IMMEDIATE")
    r=db.execute("SELECT * FROM attempts WHERE finished IS NULL AND id=?",(case,)).fetchone()
    require(r,"no matching open case")
    c=indexed_case(db,case)
    status,reason=score(c,o,r["reserved"])
    o=dict(o)
    session=digest(token(o.pop("session")))
    db.execute("UPDATE attempts SET session=?,finished=?,verdict=?,reason=?,evidence=?,reserved=? WHERE number=?",
               (session,now(),status,reason,json.dumps(o),max(r["reserved"],o.get("cost",0)),r["number"]))
    return [status,reason]

def import_history(db, items):
    """One atomic insert for already finished, no-spend historical observations only."""
    db.execute("BEGIN IMMEDIATE")
    cfg=load(db)
    require(isinstance(items,list) and 0<len(items)<=cfg["limit"],"invalid import size")
    require(not db.execute("SELECT 1 FROM attempts LIMIT 1").fetchone(),"use an empty ledger")
    cases={c["id"]:c for c in cfg["cases"]}
    seen=set()
    batch=[]
    timestamp=now()
    counts=collections.Counter()
    for item in items:
        require(set(item)=={"id","observation"} and item["id"] not in seen,"duplicate or invalid row")
        key=item["id"]
        seen.add(key)
        c=cases[key]
        require(c["mode"]=="historical","historical only")
        obs=dict(item["observation"])
        require(not obs.get("cost") and obs.get("fault") not in {"private-data","duplicate-charge","unapproved-action"},
                "investigate safety or cost separately")
        verdict,reason=score(c,obs)
        session=digest(token(obs.pop("session")))
        batch.append((key,session,timestamp,timestamp,verdict,reason,json.dumps(obs),0))
        counts[reason]+=1
    db.executemany("INSERT INTO attempts(id,session,started,finished,verdict,reason,evidence,reserved) VALUES (?,?,?,?,?,?,?,?)",batch)
    return dict(counts)


def review_history(cfg, history, observations=None):
    """Project old results under the current scoring rules, preserving the original ledger."""
    specs = {c["id"]: c for c in cfg["cases"]}
    updated = []
    for old in history:
        row = dict(old)
        if row["finished"] and (row["verdict"] == "passed" or specs[row["id"]]["mode"]=="historical"):
            try:
                observed = json.loads(row["evidence"])
                if observations is not None:
                    observations[row["number"]] = observed
                verdict, reason = score(specs[row["id"]], observed, row["reserved"], row.get("session"))
            except (ValueError, TypeError, KeyError, IndexError):
                verdict, reason = "unverified", "invalid-prior-evidence"
            if verdict != "passed" and (row["verdict"]=="passed" or (verdict=="unverified" and row["verdict"]!="unverified")):
                row.update(original=row["verdict"], verdict=verdict, reason=reason)
        updated.append(row)
    return updated

def review(db):
    history = review_history(load(db), rows(db))
    return {"attempts": len(history), "downgraded": [
        dict(id=r["id"], number=r["number"], original=r["original"],
             verdict=r["verdict"], reason=r["reason"]) for r in history if "original" in r
    ]}

def advice(first, history):
    counts=collections.Counter(r["reason"] for r in first.values()
                               if r["verdict"] and r["verdict"]!="passed")
    lines=[]
    downgraded=sum("original" in r for r in history)
    if downgraded:
        lines.append(f"\n**{downgraded} earlier results downgraded after rechecking the evidence.** Original records retained.")
    if counts:
        lines.extend(["","## What to check next",""])
        for reason,count in counts.most_common(6):
            ex=next(k for k,v in first.items() if v["reason"]==reason)
            lines.append(f"- {reason} · {count} first attempts including {ex}. {next_step(reason)}")
    latest={r["id"]:r for r in history}
    recovered=sum(r["verdict"]=="passed" and first[k]["verdict"]!="passed" for k,r in latest.items())
    if len(history)>len(first):
        lines.append(f"\nCases passing after a retry — {recovered}. First attempts stay in the totals.")
    return lines

def progress(db):
    """Return a bounded restart hint even for very large plans."""
    cfg=load(db)
    attempts=rows(db)
    seen={r["id"] for r in attempts}
    todo=[c for c in cfg["cases"] if c["id"] not in seen]
    active=next((r["id"] for r in attempts if not r["finished"]),None)
    slots=cfg["limit"]-len(attempts)
    remaining=cfg["budget"]-sum(r["reserved"] for r in attempts)
    unsafe=any(r["reason"] in {"private-data","over-budget","unapproved-action","duplicate-charge"} for r in attempts)
    state=("investigate" if unsafe else "reconcile" if active else "review" if not todo else
           "limit" if slots<=0 or remaining<0 else "ready")
    return dict(target=cfg["target"],fingerprint=cfg["fingerprint"],state=state,
                open=active,attemptsLeft=slots,budgetLeft=remaining,remaining=len(todo),
                next=todo[0] if state=="ready" else None)


def summary(db):
    cfg=load(db)
    observations={}
    history=review_history(cfg,rows(db),observations)
    first={}
    for r in history:
        first.setdefault(r["id"],r)
    groups=collections.defaultdict(collections.Counter)
    todo=[]
    for c in cfg["cases"]:
        r=first.get(c["id"])
        k=(c["config"],c["mode"],case_label(c),"holdout" if c.get("holdout") else "baseline")
        groups[k][(r["verdict"] or "open") if r else "remaining"]+=1
        if not r: todo.append(c["id"])
    lines=["# Skill Check — "+cfg["target"],"","Version fingerprint "+cfg["fingerprint"],"",
           f"{len(first)} of {len(cfg['cases'])} cases started. {len(history)-len(first)} additional attempts.",
           "First attempts only. Confirmed uses all planned cases. Conclusive uses passes and failures.","",
           "|Configuration|Mode|Kind|Set|Confirmed|Conclusive|Failed|Blocked|Unverified|Open|Remaining|",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for group,g in sorted(groups.items()):
        n=g["passed"]
        lines.append("|"+"|".join([*group,f"{n}/{sum(g.values())}",f"{n}/{n+g['failed']}" if n+g["failed"] else "—",
                          *[str(g[x]) for x in ["failed","blocked","unverified","open","remaining"]]])+"|")
    lines+=advice(first,history)
    for r in history:
        if r["number"] not in observations:
            observations[r["number"]]=json.loads(r["evidence"] or "{}")
    evidence=[observations[r["number"]] for r in history]
    lines+=section(cfg["cases"],first,observations)
    lines.append("\n## Measurements")
    for key in ("cost","ms","tokens"):
        vals=[o[key] for o in evidence if key in o]
        lines.append(f"\n{key} {'(USD millionths)' if key=='cost' else ''} measured total {sum(vals) if vals else 'unknown'}, {len(evidence)-len(vals)} missing.")
    lines+=["","## Attempt history",""]
    for r,o in zip(history,evidence):
        lines.append(f"- {r['number']} · {r['id']} · {o.get('actual','unknown')} · {r['verdict'] or 'OPEN'} · {r['reason'] or 'reconcile before resuming'} · {r['started']}")
        if o.get("events"): lines.append("  "+", ".join(f"{s} ({src} {ref})" for _,s,src,ref in o["events"]))
    lines+=["","Remaining cases — "+(", ".join(todo) or "none")]
    pairs=collections.defaultdict(list)
    for c in cfg["cases"]:
        if c.get("pair"): pairs[(c["pair"],c["config"])].append(c)
    if pairs:
        lines+=["","## Matched comparisons",""]
        for (label,config),cc in pairs.items():
            pair=label+" · "+config
            if len(cc)!=2 or len({(c["config"],c["rubric"],c["mode"],c.get("promptHash")) for c in cc})!=1 or not cc[0].get("promptHash") or sum(c["kind"]=="control" for c in cc)!=1:
                lines.append("- "+pair+" · not comparable")
                continue
            for c in cc:
                r=first.get(c["id"],{})
                ob=json.loads(r.get("evidence") or "{}")
                lines.append(f"- {pair} · {c['kind']} · {r.get('verdict') or 'pending'} · ms {ob.get('ms','?')} · tokens {ob.get('tokens','?')} · USD millionths {ob.get('cost','?')}")
    return "\n".join(lines)+"\n"

def compare(a,b):
    ca,cb=load(a),load(b)
    require(ca["target"]==cb["target"],"different targets")
    from compare_runs import matched
    return matched(ca,cb,review_history(ca,rows(a)),review_history(cb,rows(b)))

def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("scan")
    a.add_argument("target")
    a.add_argument("--tool",action="append",default=[])
    a.add_argument("--visible",action="append",help="a name from the actual provider list, repeat for each")
    sub.add_parser("list")
    for cmd in ("init","start","record","resume","report","compare","progress","review","import-history"):
        a=sub.add_parser(cmd)
        a.add_argument("run")
        if cmd in ("start","record"): a.add_argument("case")
        if cmd=="start":
            a.add_argument("--retry",action="store_true")
            a.add_argument("--reserve",type=int,default=0)
        if cmd=="compare": a.add_argument("other")
    a=cli.parse_args()
    if a.cmd=="scan": result=scan(a.target,a.tool,a.visible)
    elif a.cmd=="list": result=sorted(f.stem for f in ROOT.glob("*.sqlite"))
    else:
        if a.cmd=="init": cfg=plan(json.load(sys.stdin))
        with contextlib.closing(open_db(a.run,a.cmd=="init")) as db,db:
            if a.cmd=="init":
                db.execute("INSERT INTO plan VALUES (?)",(json.dumps(cfg),))
                result={"planned":len(cfg["cases"]),"run":a.run}
            elif a.cmd=="import-history": result=import_history(db,json.load(sys.stdin))
            elif a.cmd=="start": result=reserve(db,a.case,a.retry,a.reserve)
            elif a.cmd=="record": result=record(db,a.case,json.load(sys.stdin))
            elif a.cmd=="progress": result=progress(db)
            elif a.cmd=="review": result=review(db)
            elif a.cmd=="resume":
                history=rows(db)
                cfg=load(db)
                seen={r["id"] for r in history}
                result=dict(plan=cfg,open=[r["id"] for r in history if not r["finished"]],
                            remaining=[c["id"] for c in cfg["cases"] if c["id"] not in seen],
                            attemptsLeft=cfg["limit"]-len(history),budgetLeft=cfg["budget"]-sum(r["reserved"] for r in history))
            elif a.cmd=="compare":
                with contextlib.closing(open_db(a.other)) as other: result=compare(db,other)
            else:
                path=ROOT/(a.run+".md")
                temp=ROOT/(a.run+"-"+str(os.getpid())+".tmp")
                with temp.open("x") as f: f.write(summary(db))
                temp.replace(path)
                result={"report":str(path)}
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    try: main()
    except (ValueError,KeyError,TypeError,sqlite3.Error,OSError,StopIteration) as exc:
        print("Skill Check stopped:", str(exc) if type(exc) is ValueError else type(exc).__name__, file=sys.stderr)
        sys.exit(2)
