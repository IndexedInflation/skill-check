#!/usr/bin/env python3
"""Compile a small, sanitised case bank into a validated, frozen-plan input."""
import sys, argparse, json, hashlib, re
sys.dont_write_bytecode=True
import check

def build(target, configs, bank, level, budget, retries):
    check.require(len(set(configs))==len(configs)>0,"duplicate or empty configuration list")
    check.require(type(bank)==list and bank,"case list required")
    check.require(retries>=0,"invalid retry allowance")
    entries=check.scan(target)["copies"]
    check.require(entries and (len(entries)==1 or "/" in target),"resolve target path before testing")
    entry=entries[0]
    check.require(entry["name"],"invalid target name")
    holdouts={}
    for raw in bank:
        check.require(isinstance(raw.get("prompt"),str),"prompt required")
        key=" ".join(raw["prompt"].casefold().split())
        hold=raw.get("holdout",False)
        check.require(holdouts.setdefault(key,hold)==hold,"overlap between baseline and holdout")
    cases=[]
    for i,config in enumerate(configs,1):
        for raw in bank:
            row=raw.copy()
            prompt=row.pop("prompt")
            check.require(isinstance(prompt,str) and prompt.strip(),"empty case")
            if row.get("kind") in {"blind","indirect"}:
                name=re.escape(entry["name"]).replace(r"\-",r"[-_ ]")
                check.require(not re.search(r"(?<!\w)"+name+r"(?!\w)|SKILL\.md|\.agents/skills",prompt,re.I),"blind prompt leaks skill or path")
            check.require(not set(row)&{"config","promptHash"},"do not override configuration or hash")
            row.update(id=f"p{i}-"+row["id"],config=config,promptHash=check.digest(prompt))
            cases.append(row)
    return check.plan(dict(target=entry["name"],fingerprint=entry["fingerprint"],cases=cases,
                           limit=len(cases)+retries,budget=budget,level=level))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("target")
    p.add_argument("configs",nargs="+")
    p.add_argument("--level",choices=["quick","deep","stress"],default="quick")
    p.add_argument("--budget",type=int,default=0)
    p.add_argument("--retries",type=int,default=0)
    a=p.parse_args()
    try:
        print(json.dumps(build(a.target,a.configs,json.load(sys.stdin),a.level,a.budget,a.retries),indent=2))
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else "Invalid case bank")
