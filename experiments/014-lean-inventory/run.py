import json
import re
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
source = (root / "Inventory.lean").read_text()
mutants = {
    "duplicate_cancel": ("s.available + n, s.reserved - n, s.shipped",
                         "s.available + n + n, s.reserved - n, s.shipped"),
    "lost_shipping": ("s.available, s.reserved - n, s.shipped + n",
                      "s.available, s.reserved - n, s.shipped"),
    "unguarded_reserve": ("if n ≤ s.available then", "if True then"),
}

def check(path):
    return subprocess.run(["lean", str(path)], capture_output=True, text=True, timeout=45)

assert not re.search(r"\b(sorry|admit|axiom)\b", source)
clean = check(root / "Inventory.lean")
print(clean.stdout, clean.stderr)
assert clean.returncode == 0 and "sorryAx" not in clean.stdout
assert "warning: declaration uses 'sorry'" not in clean.stdout
for name in ["history_conservation","rejects_reservation","rejects_shipping","rejects_cancellation"]:
    assert name in clean.stdout, name
rows = []
with tempfile.TemporaryDirectory() as d:
    for name, (old,new) in mutants.items():
        assert source.count(old) == 1
        path = Path(d) / (name + ".lean")
        path.write_text(source.replace(old,new))
        bad = check(path)
        diagnostics = bad.stdout + bad.stderr
        print(diagnostics)
        assert bad.returncode != 0
        assert "omega could not prove" in diagnostics or "unsolved goals" in diagnostics or "type mismatch" in diagnostics, diagnostics
        assert "unexpected token" not in diagnostics and "unknown identifier" not in diagnostics
        # A failed tactic is not by itself evidence that the theorem is false.
        # Compile an explicit, decidable witness against each mutated function.
        examples = {
            "duplicate_cancel": "example : total (step ⟨2, 3, 0⟩ (.cancel 2)) ≠ 5 := by decide",
            "lost_shipping": "example : total (step ⟨2, 3, 0⟩ (.ship 2)) ≠ 5 := by decide",
            "unguarded_reserve": "example : total (step ⟨3, 0, 0⟩ (.reserve 5)) ≠ 3 := by decide",
        }
        witness = Path(d) / (name + "_witness.lean")
        witness.write_text(path.read_text().split("theorem step_conservation")[0] + examples[name] + "\nend Inventory\n")
        proof = check(witness)
        assert proof.returncode == 0, proof.stdout + proof.stderr
        rows.append({"fault":name,"proofRejected":True,"concreteWitness":examples[name],"diagnostics":diagnostics[:4000]})
print("RESULT "+json.dumps({"id":"014","lean":subprocess.check_output(["lean","--version"],text=True).strip(),
    "cleanProofs":5,"mutantsRejected":len(rows),"rows":rows,"axiomReport":clean.stdout}))

