#!/usr/bin/env python3
"""Extract candidate observations from public T3 activity. Never persist raw text."""
import argparse, hashlib, json, re, sys


def extract(items,name):
    # Tool metadata is a lead only. A shell command may print fake content.
    results=[]
    for x in items:
        if x.get('visibility')=='inherited': continue
        text=x.get('text') or ''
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
                label='load' if ('<skill_content' in str(obj.get('output',''))) else 'load-attempt'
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
    name=a.parse_args().target
    data=json.load(sys.stdin)
    items=data if isinstance(data,list) else data['items']
    print(json.dumps({"more_pages":data.get("hasMore") if isinstance(data,dict) else None,
                      "truncated_positions":[x.get("position") for x in items if x.get("textTruncated")],
                      "candidates":extract(items,name)},indent=2))
