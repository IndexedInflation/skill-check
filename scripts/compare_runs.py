"""Matched first-attempt comparisons. Separate coverage loss from behavioural regression."""
from statistics import median
from reads import label

def matched(ca, cb, ha, hb):
    def by_case(cfg, history):
        first={}
        for r in history:
            first.setdefault(r["id"],r)
        return {c["id"]:(c,first.get(c["id"]) or {}) for c in cfg["cases"]}
    a,b=by_case(ca,ha),by_case(cb,hb)
    changes={}
    improved=[]
    regressed=[]
    coverage_lost=[]
    samples={}
    import json
    for key in sorted(set(a)|set(b)):
        if key not in a or key not in b or a[key][0]!=b[key][0] or not a[key][0].get("promptHash"):
            changes[key]="not comparable"
            continue
        c,x=a[key]
        y=b[key][1]
        before=x.get("verdict","remaining") or "open"
        after=y.get("verdict","remaining") or "open"
        if before!=after:
            changes[key]=[before,after]
        if (before,after)==("failed","passed"): improved.append(key)
        if (before,after)==("passed","failed"): regressed.append(key)
        if before in ("passed","failed") and after not in ("passed","failed"): coverage_lost.append(key)
        if before!=after or before!="passed": continue
        group=(c["config"],c["mode"],label(c),bool(c.get("holdout")))
        series=samples.setdefault(group,{"ms":[],"tokens":[],"cost":[]})
        old,new=(json.loads(r["evidence"]) for r in (x,y))
        for field,values in series.items():
            if field in old and field in new: values.append(new[field]-old[field])
    metrics=[]
    for (config,mode,kind,holdout),series in sorted(samples.items()):
        metrics.append(dict(config=config,mode=mode,kind=kind,holdout=holdout,
            medianAfterMinusBefore={k:{"pairs":len(v),"delta":median(v) if v else None} for k,v in series.items()}))
    return dict(before=ca["fingerprint"],after=cb["fingerprint"],changes=changes,improved=improved,
                regressed=regressed,lostCoverage=coverage_lost,matchedPasses=metrics)
