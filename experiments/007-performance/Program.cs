using System.Text.Json;
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;

[MemoryDiagnoser]
[ShortRunJob]
public class Workload
{
    private const int Accounts = 128;
    private const int Events = 10000;
    private (int Account, int Amount)[] rows = [];

    [GlobalSetup]
    public void Setup()
    {
        rows = Enumerable.Range(0, Events).Select(i => (i % Accounts, i % 17 + 1)).ToArray();
        var expected = Enumerable.Range(0, Accounts)
            .Select(account => Enumerable.Range(0, (Events - 1 - account) / Accounts + 1)
                .Sum(j => (account + Accounts * j) % 17 + 1)).ToArray();
        if (!Scan().SequenceEqual(expected) || !Indexed().SequenceEqual(expected))
            throw new InvalidOperationException("Aggregation differs from arithmetic oracle");
    }

    [Benchmark(Baseline = true)]
    public int[] Scan()
    {
        var totals = new int[Accounts];
        for (int a = 0; a < Accounts; a++)
            foreach (var row in rows)
                if (row.Account == a) totals[a] += row.Amount;
        return totals;
    }

    [Benchmark]
    public int[] Indexed()
    {
        var totals = new int[Accounts];
        foreach (var row in rows)
            totals[row.Account] += row.Amount;
        return totals;
    }
}

public static class Program
{
    public static void Main()
    {
        new Workload().Setup();
        var summary = BenchmarkRunner.Run<Workload>();
        var reports = summary.Reports.ToArray();
        if (reports.Length != 2 || reports.Any(r => !r.Success || r.ResultStatistics is null))
            throw new InvalidOperationException("Benchmark did not complete both methods");
        var rows = reports.Select(r => new {
            method = r.BenchmarkCase.Descriptor.WorkloadMethod.Name,
            meanNs = r.ResultStatistics!.Mean,
            stddevNs = r.ResultStatistics.StandardDeviation
        }).ToArray();
        Console.WriteLine("RESULT " + JsonSerializer.Serialize(new {id="007-bdn", accounts=128, events=10000, correctness=true, rows}));
    }
}

