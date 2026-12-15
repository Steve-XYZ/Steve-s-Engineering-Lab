"""Secondary comparison including tools each participant received."""
import json
from pathlib import Path
import sys
from bench import BASE, workspace
from mutations import FAULTS, install, probe
from summarize import read


def main(folder):
    caught = {}
    for name, source in [("smoke", "starter/smoke.py"), ("replay", "tools/replay.py"),
                         ("model", "tools/model.py")]:
        with workspace("control") as lab:
            assert probe(lab, BASE / source) == "pass"
        caught[name] = set()
        for fault in FAULTS:
            with workspace("control") as lab:
                install(lab, fault)
                result = probe(lab, BASE / source)
                assert result in {"pass", "caught"}
                if result == "caught":
                    caught[name].add(fault)
    for arm in "ABCDE":
        row = dict(read(folder / f"{arm}-mutations.jsonl"))[arm]
        assert row["clean"] == "pass"
        caught[arm] = {k for k,v in row.items() if v == "caught"} | caught["smoke"]
        if arm in "CE":
            caught[arm].update(caught["replay"])
        if arm == "E":
            caught[arm].update(caught["model"])
    print(json.dumps({k: sorted(v) for k,v in caught.items()}, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "evidence"))
