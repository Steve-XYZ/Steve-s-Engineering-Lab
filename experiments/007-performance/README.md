# 007: Performance engineering with BenchmarkDotNet

Question: what happens when per-account aggregation repeatedly scans an event array versus building an index in one pass?

Generate 10,000 deterministic events across 128 accounts. Both implementations return all account totals. Check every total against a separately computed arithmetic oracle before timing. BenchmarkDotNet 0.14.0 ShortRun and MemoryDiagnoser measure the real .NET 8 methods, including allocation of result arrays. Retain absolute means, standard deviations, and the allocation report from the runner. Timing assertions never use a fixed speedup threshold.

    dotnet run -c Release --project experiments/007-performance/Bench.csproj

A dependency-free Python timing comparison with the same workload is also available:

    python3 experiments/007-performance/run.py

Run on the same host with identical workload, not against production. A microbenchmark is not an endpoint latency test; the Python result is not a .NET measurement.
