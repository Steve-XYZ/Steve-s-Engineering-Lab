import json
import re
import subprocess
import tempfile
from pathlib import Path
root = Path(__file__).resolve().parent
source = (root / "Access.lean").read_text()
mutants = {
    "cross_tenant_admin": ("| .admin t => decide (t = r.tenant)", "| .admin _ => true"),
    "member_escalation": ("| .member _ => false", "| .member _ => true"),
}

def check(path):
    return subprocess.run(["lean", str(path)], capture_output=True, text=True, timeout=45)
assert not re.search(r"\b(sorry|admit|axiom)\b",source)
good = check(root/"Access.lean")
print(good.stdout,good.stderr)
assert good.returncode == 0 and "sorryAx" not in good.stdout
assert "warning: declaration uses 'sorry'" not in good.stdout
assert all(x in good.stdout for x in ["admin_history_frame","member_history_noop","user_frame","admin_can_grant_or_revoke"])
rows=[]
with tempfile.TemporaryDirectory() as d:
    for name,(old,new) in mutants.items():
        assert source.count(old)==1
        p=Path(d)/(name+".lean")
        p.write_text(source.replace(old,new))
        b=check(p)
        diag=b.stdout+b.stderr
        print(diag)
        assert b.returncode!=0 and ("unsolved goals" in diag or "type mismatch" in diag or "tactic" in diag),diag
        assert "unexpected token" not in diag and "unknown identifier" not in diag
        rows.append({"fault":name,"proofRejected":True,"diagnostics":diag[:4000]})
print("RESULT "+json.dumps({"id":"018","cleanProofs":6,"mutantsRejected":len(rows),"rows":rows,"axiomReport":good.stdout}))

