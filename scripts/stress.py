#!/usr/bin/env python3
"""Exhaustive offline scorer checks. Independent acceptance rules. No live sessions."""
import argparse, itertools, json, re, sys, time
sys.dont_write_bytecode=True
import check

# Keep the oracle independent of check.score. Every accepted ordinary trace must
# contain an actual read, then application, then one final verification.
# Across interruptions, only a verified recovery permits more work.
ALPHABET={
    "B":("blocked","system"),"R":("recovered","trace"),
    "U":("recovered","review"),"A":("applied","artifact"),
    "L":("loaded","trace"),"X":("executed","trace"),
    "S":("skipped","trace"),"V":("verified","review"),
}
BALANCED=re.compile(r"(?:[LAX]|B+R)*V")
def accept(seq):
    if not seq.endswith("V") or "L" not in seq or "A" not in seq or seq.index("A")<seq.index("L"):
        return False
    # A guide can be consulted during an outage. It cannot resolve it.
    return BALANCED.fullmatch(seq.replace("L","")) is not None

def matrix(scorer,depth):
    rules={"kind":"blind","config":"local","steps":["loaded","applied","verified"],"mode":"fixture"}
    obs={"actual":"local","clean":True,"complete":True}
    examples=[]
    total=fp=fn=good=0
    start=time.perf_counter()
    for size in range(depth+1):
        for chars in itertools.product(ALPHABET,repeat=size):
            seq="".join(chars)
            want=accept(seq)
            obs["events"]=[[n,*ALPHABET[t],f"e{n}"] for n,t in enumerate(chars)]
            status,reason=scorer(rules,obs)
            got=status=="passed"
            total+=1
            good+=want
            if want!=got:
                fp+=int(got)
                fn+=int(want)
                if len(examples)<10:
                    examples.append([seq,want,status,reason])
    return dict(depth=depth,distinct=total,expectedPass=good,falsePass=fp,falseReject=fn,
                examples=examples,seconds=round(time.perf_counter()-start,3))

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--depth",type=int,default=5,help="Maximum event count. Each extra event multiplies work by about eight.")
    a=cli.parse_args()
    if a.depth<3: cli.error("at least three events needed for a valid trace")
    print("Planned synthetic traces:",(8**(a.depth+1)-1)//7,file=sys.stderr)
    result=matrix(check.score,a.depth)
    print(json.dumps(result,indent=2))
    sys.exit(int(bool(result["falsePass"] or result["falseReject"])))
