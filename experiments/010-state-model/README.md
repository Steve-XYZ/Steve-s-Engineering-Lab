# 010: Financial state machine model checking

Question: can a model checker find a duplicate settlement that survives a happy path?

Two request IDs can reserve one unit each from account A, then settle to B or cancel back to A. Initial total is two units; the invariant is A + B + reserved = 2. Each request has four states. The faulty model permits settling a previously settled request again. TLC checks the correct and faulty TLA+ models using the same constants. The Python breadth-first traversal independently records reachable states and the shortest counterexample.

    python3 experiments/010-state-model/run.py
    curl -fL https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar -o /tmp/tla2tools.jar
    python3 experiments/010-state-model/tlc.py /tmp/tla2tools.jar

Exhaustiveness applies only to the bounded model (two requests, two initial units). It is not a proof of a C# implementation or liveness, and no refinement relation is established.
