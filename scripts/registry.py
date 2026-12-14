#!/usr/bin/env python3
"""Read provider inventories without launching a model. Never print skill bodies."""
import argparse, json, re, subprocess, tempfile
from pathlib import Path

def parse(provider, data, target):
    if provider=="codex":
        sections=[part.get("text","") for msg in json.loads(data) if msg.get("role")=="developer"
                  for part in msg.get("content",[]) if "### Skill roots" in part.get("text","") and "### Available skills" in part.get("text","")]
        if len(sections)!=1: raise ValueError("unrecognised skill inventory")
        roots,entries=sections[0].split("### Available skills",1)
        paths=dict(re.findall(r"^- `(r[0-9]+)` = `([^`]+)`",roots,re.M))
        listed=re.findall(r"^- ([^\n]+?): \(file: (r[0-9]+)/([^\n]+/SKILL\.md)\)",entries,re.M)
        if not listed or any(root not in paths for _,root,_ in listed): raise ValueError("unresolved root")
        return [(str(Path(paths[root])/rel),True) for name,root,rel in listed if name==target]
    if provider=="opencode":
        items=json.loads(data)
        if not isinstance(items,list) or not all(isinstance(x,dict) and "name" in x and "location" in x for x in items):
            raise ValueError("invalid inventory")
        return [(x["location"],True) for x in items if x["name"]==target]
    lines=[s.split("\t") for s in data.splitlines() if s.strip()]
    if lines and lines[0][0]=="NAME": lines=lines[1:]
    if not lines or any(len(row)<5 or row[2] not in ("on","off","user-invocable-only") for row in lines):
        raise ValueError("unexpected format")
    return [(r[-1],r[2] if r[2]=="user-invocable-only" else r[2]=="on") for r in lines if r[0]==target]

def inspect(provider,target):
    cmd={"codex":["codex","debug","prompt-input"],"opencode":["opencode","debug","skill"],"muse":["muse","skills","list"]}[provider]
    try:
        # A pipe can truncate a large OpenCode inventory mid-JSON.
        with tempfile.TemporaryFile() as f:
            subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.DEVNULL,timeout=20,check=True)
            f.seek(0)
            entries=parse(provider,f.read().decode(),target)
        paths=[]
        for location,enabled in entries:
            path=Path(location.replace("$HOME/",str(Path.home())+"/")).expanduser()
            paths.append({"location":str(path).replace(str(Path.home()),"~"),"enabled":enabled is True or enabled=="user-invocable-only","manual_only":enabled=="user-invocable-only",
                          "same_as_shared":path.is_file() and path.resolve()==(Path.home()/".agents/skills"/target/"SKILL.md").resolve()})
        return {"provider":provider,"status":"listed" if paths else "absent","matches":paths}
    except (ValueError,OSError,subprocess.SubprocessError,TypeError,AttributeError) as err:
        return {"provider":provider,"status":"unverified","reason":type(err).__name__}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("target")
    p.add_argument("providers",choices=["opencode","muse","codex"],nargs="+")
    a=p.parse_args()
    print(json.dumps([inspect(provider,a.target) for provider in a.providers],indent=2))
