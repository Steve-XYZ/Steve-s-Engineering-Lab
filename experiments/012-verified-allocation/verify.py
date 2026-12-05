import json
import re
import subprocess
import sys
from pathlib import Path
root=Path(__file__).resolve().parent
exe=str(Path(sys.argv[1]).resolve())
v=subprocess.run([exe,"--version"],text=True,capture_output=True,check=True).stdout.strip()
results=[]
for filename in ["Good.dfy","Bad.dfy"]:
    p=subprocess.run([exe,"verify","--verification-time-limit","30",str(root/filename)],
                     cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    print(p.stdout)
    m=re.search(r"(\d+) verified, (\d+) errors?",p.stdout)
    assert m,p.stdout
    verified,errors=map(int,m.groups())
    if filename=="Good.dfy":
        assert p.returncode==0 and errors==0 and verified>=2,p.stdout
    else:
        assert p.returncode!=0 and errors>=2 and "postcondition" in p.stdout.lower(),p.stdout
        assert "parse errors" not in p.stdout.lower() and "resolution/type errors" not in p.stdout.lower(),p.stdout
    results.append({"file":filename,"exit":p.returncode,"verified":verified,"errors":errors})
print("RESULT "+json.dumps({"id":"012-dafny","version":v,"rows":results}))

