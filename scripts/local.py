#!/usr/bin/env python3
"""Local file integrity probe. Deliberately makes no claims about live selection."""
import argparse, datetime, os, secrets, sys
from pathlib import Path
sys.dont_write_bytecode=True
from check import scan, ROOT
from registry import inspect

def render(result):
    lines=["# Skill Check · local inspection","",datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),""]
    if not result["copies"]: lines.append("No readable entry at the checked paths.")
    elif result["warnings"]: lines.append("Review required before relying on this installation.")
    else: lines.append("Readable entry found. No local warnings in the checks below.")
    for item in result["copies"]:
        lines+=["",f"- Entry name · {item['name'] or 'missing'}",f"- Location · {item['path']}",
                f"- Additional paths · {', '.join(item['aliases']) or 'none found'}",f"- Entry hash · {item['entry']}",f"- Version fingerprint · {item['fingerprint']}"]
    if result.get("inventories"):
        lines+=["","## Provider inventories",""]
        for inv in result["inventories"]:
            matches=inv.get("matches",[])
            descriptions=[("manual only" if m["manual_only"] else "enabled" if m["enabled"] else "disabled")+" · "+m["location"] for m in matches]
            lines.append("- "+inv["provider"]+" · "+inv["status"]+" · "+(", ".join(descriptions) or inv.get("reason","no matching entry")))
    lines+=["","## Warnings",""]+["- "+w for w in result["warnings"]]
    if not result["warnings"]: lines.append("None reported.")
    lines+=["","Checked common local paths, entry name and description, duplicate copies, relative Markdown links and requested executable names.",
            "Visibility beyond the listed inventories, automatic selection, permissions, actual use and quality remain unverified.",""]
    return "\n".join(lines).replace(str(Path.home()),"~")

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("target")
    p.add_argument("--tool",action="append",default=[])
    p.add_argument("--visible",action="append")
    p.add_argument("--provider",choices=["codex","opencode","muse"],action="append",default=[])
    p.add_argument("--stdout",action="store_true")
    a=p.parse_args()
    data=scan(a.target,a.tool,a.visible)
    if a.provider and data["copies"] and data["copies"][0]["name"]:
        entry=data["copies"][0]
        data["inventories"]=[inspect(provider,entry["name"]) for provider in dict.fromkeys(a.provider)]
        for inv in data["inventories"]:
            matches=inv.get("matches",[])
            if len(matches)!=1 or not matches[0]["enabled"]:
                data["warnings"].append(inv["provider"]+" · check availability ("+inv["status"]+")")
            elif Path(matches[0]["location"]).expanduser().resolve()!=(Path(entry["path"])/"SKILL.md").resolve():
                data["warnings"].append(inv["provider"]+" · different skill copy")
    body=render(data)
    if a.stdout: print(body)
    else:
        ROOT.mkdir(parents=True,mode=0o700,exist_ok=True)
        if ROOT.is_symlink() or ROOT.stat().st_uid!=os.getuid() or ROOT.stat().st_mode&0o077:
            sys.exit("Private report directory required")
        dest=ROOT/("local-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(4)+".md")
        with dest.open("x") as f: f.write(body)
        print(dest)
    return int(bool(data["warnings"]))

if __name__=="__main__": sys.exit(main())
