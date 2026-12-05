import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
jar=Path(sys.argv[1]).resolve()
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    for cfg in ("Good","Bad"):
        p=subprocess.run(["java","-jar",str(jar),"-workers","1","-config",cfg+".cfg",
                          "-metadir",str(Path(tmp)/cfg),"Ledger.tla"],
                         cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
        print(p.stdout)
        if cfg=="Good":
            assert p.returncode==0 and "No error has been found" in p.stdout,p.stdout
        else:
            assert p.returncode!=0 and "Invariant Conservation is violated" in p.stdout,p.stdout
        m=re.findall(r"([\d,]+) states generated, ([\d,]+) distinct states found",p.stdout)
        rows.append({"case":cfg,"exit":p.returncode,"generated":int(m[-1][0].replace(",","")) if m else None,
                     "distinct":int(m[-1][1].replace(",","")) if m else None,
                     "invariantViolated":cfg=="Bad"})
print("RESULT "+json.dumps({"id":"010-tlc","version":"1.7.4","jarSha256":hashlib.sha256(jar.read_bytes()).hexdigest(),"rows":rows}))

