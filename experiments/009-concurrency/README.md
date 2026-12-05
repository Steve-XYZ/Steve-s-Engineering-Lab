# 009: Systematic concurrency testing

Question: can systematic scheduling expose an overspend that a sequential test cannot?

Two withdrawals of 7 race against balance 10. Sequential execution allows exactly one. An unsafe check-then-act implementation reads before yielding and may spend twice; the corrected implementation rechecks and commits under a lock. The small Python scheduler enumerates every order of two two-step operations, preserving local order. It gives the exact finite-model counterexample. The Coyote arm tests the real C# async code with binary rewriting and 200 seeded scheduling attempts, checking the ledger assertion rather than accepting arbitrary tool errors.

    python3 experiments/009-concurrency/run.py
    dotnet build -c Release experiments/009-concurrency/Race.csproj
    dotnet tool install --global Microsoft.Coyote.CLI --version 1.7.11
    DOTNET_ROLL_FORWARD=Major coyote rewrite experiments/009-concurrency/bin/Release/net8.0/Race.dll
    dotnet experiments/009-concurrency/bin/Release/net8.0/Race.dll

Coyote explores schedules, not an exhaustive proof of all real execution. The Python model is exhaustive only over its explicit six schedules.
