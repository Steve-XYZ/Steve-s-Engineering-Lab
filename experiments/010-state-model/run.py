from collections import deque
import json
def next_states(s,broken):
    a,b,phases=s
    for i,p in enumerate(phases):
        choices=[]
        if p=="new" and a>0:
            choices.append(("reserve",a-1,b,"reserved"))
        if p=="reserved" or (broken and p=="settled"):
            choices.append(("settle",a,b+1,"settled"))
        if p=="reserved":
            choices.append(("cancel",a+1,b,"cancelled"))
        for action,x,y,z in choices:
            new=list(phases);new[i]=z
            yield f"{action}({i+1})",(x,y,tuple(new))

def check(broken):
    root=(2,0,("new","new"))
    queue=deque([(root,[])])
    seen={root}
    edges=0
    while queue:
        s,path=queue.popleft()
        a,b,phases=s
        if a<0 or b<0 or a+b+phases.count("reserved")!=2:
            return {"visited":len(seen),"edges":edges,"counterexample":path,"state":s}
        for action,n in next_states(s,broken):
            edges+=1
            if n not in seen:
                seen.add(n);queue.append((n,path+[action]))
    return {"visited":len(seen),"edges":edges,"counterexample":None}
good=check(False)
bad=check(True)
assert good["counterexample"] is None and good["visited"]==16
assert bad["counterexample"] and len(bad["counterexample"])==3
print("RESULT "+json.dumps({"id":"010-model","correct":good,"faulty":bad}))

