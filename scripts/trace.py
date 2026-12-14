#!/usr/bin/env python3
"""Extract candidate observations from public T3 activity. Never persist raw text."""
import argparse, hashlib, json, re, sys


def matches_body(output, name, entry):
    """Recognise a complete OpenCode skill response, never a shell echo."""
    if not isinstance(output, str) or not entry:
        return False
    entry = entry.replace("\r\n", "\n")
    body = re.sub(r"\A---[ \t]*\n.*?\n---[ \t]*\n", "", entry, count=1, flags=re.S).strip()
    header = f'<skill_content name="{name}">'
    text = output.replace("\r\n", "\n").strip()
    if not body or not text.startswith(header) or not text.endswith("</skill_content>"):
        return False
    content = text[len(header):-len("</skill_content>")].strip()
    heading = f"# Skill: {name}\n"
    if content.startswith(heading):
        content = content[len(heading):].lstrip()
    return content == body or content.startswith(body + "\n\nBase directory for this skill: ")


def extract(items,name,entry=None,*,include_attempts=False):
    # Tool metadata is a lead only. A shell command may print fake content.
    results=[]
    for x in items:
        if x.get('visibility')=='inherited': continue
        text=x.get('text') or ''
        if not isinstance(text,str): continue
        kind=x.get('type')
        if kind not in ('dynamic_tool','command_execution','tool_call','tool_result'): continue
        pos=x.get('position')
        if type(pos) is not int: continue
        label='other'
        if kind in ('dynamic_tool','tool_call','tool_result'):
            try: obj=json.loads(text)
            except ValueError: obj={}
            if not isinstance(obj,dict): continue
            inp=obj.get('input',{})
            if not isinstance(inp,dict): continue
            if obj.get('toolName')=='skill' and inp.get('name')==name:
                label='load-attempt'
                if x.get('status')=='completed' and not x.get('textTruncated') and not obj.get('error') and not obj.get('isError'):
                    output=obj.get('output')
                    if entry is not None:
                        if matches_body(output,name,entry): label='body-match'
                    elif isinstance(output,str) and output.strip().startswith(f'<skill_content name="{name}">') and output.strip().endswith('</skill_content>'):
                        label='load'
            elif include_attempts and obj.get('toolName')=='skill':
                # Keep failures visible, but never repair a name into a successful read.
                requested = inp.get("name")
                if isinstance(requested, str) and requested.strip().splitlines()[-1:] == [name]:
                    label = 'malformed-target-attempt'
                else:
                    label = 'other-skill-attempt'
            elif obj.get('toolName')=='read' and str(inp.get('filePath','')).endswith('/'+name+'/SKILL.md'):
                label='read-attempt'
        elif kind=='command_execution':
            command=text.split('\n',1)[0]
            match=re.search(r'/'+re.escape(name)+r'/(SKILL\.md|find|checked saved|checked run|scripts/[^ ]+ (?:search|get))(?=\s|$|[\x22\x27;])',command)
            if match: label=match[1].split()[-1]+'-attempt'
            elif re.search(r'/'+re.escape(name)+r'/scripts/[^/ \n]+',command): label='helper-attempt'
        if label!='other':
            results.append(dict(position=pos,candidate=label,completed=x.get('status')=='completed',
                                 truncated=bool(x.get('textTruncated')),ref='event-'+str(pos)+'-'+hashlib.sha256(text.encode()).hexdigest()[:12]))
    return sorted(results,key=lambda x:x['position'])

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('target')
    a.add_argument('--entry',help='Compare the full skill response against this local SKILL.md')
    args=a.parse_args()
    name=args.target
    entry=None
    if args.entry:
        from pathlib import Path
        entry=Path(args.entry).read_text(encoding="utf-8")
    data=json.load(sys.stdin)
    items=data if isinstance(data,list) else data['items']
    candidates=extract(items,name,entry,include_attempts=True)
    warning_types={"malformed-target-attempt","other-skill-attempt"}
    warnings=[c for c in candidates if c["candidate"] in warning_types]
    print(json.dumps({"more_pages":data.get("hasMore") if isinstance(data,dict) else None,
                      "truncated_positions":[x.get("position") for x in items if x.get("textTruncated")],
                      "review_attempts":warnings,
                      "candidates":[c for c in candidates if c["candidate"] not in warning_types]},indent=2))
