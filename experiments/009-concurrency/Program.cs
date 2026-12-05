using System.Text.Json;
using Microsoft.Coyote;
using Microsoft.Coyote.Specifications;
using Microsoft.Coyote.SystematicTesting;

public static class Program
{
    private static async Task Exercise(bool unsafeCode)
    {
        int balance = 10;
        int accepted = 0;
        object gate = new();

        async Task Withdraw()
        {
            if (unsafeCode)
            {
                int observed = balance;
                await Task.Yield();
                if (observed >= 7)
                {
                    balance -= 7;
                    accepted++;
                }
            }
            else
            {
                await Task.Yield();
                lock (gate)
                {
                    if (balance >= 7)
                    {
                        balance -= 7;
                        accepted++;
                    }
                }
            }
        }

        await Task.WhenAll(Task.Run(Withdraw), Task.Run(Withdraw));
        Specification.Assert(balance == 3 && accepted == 1, "LEDGER_OVERSOLD: balance={0}, accepted={1}", balance, accepted);
    }

    public static void Main()
    {
        var rows = new List<object>();
        foreach (bool unsafeCode in new[] { false, true })
        {
            var cfg = Configuration.Create().WithTestingIterations(200).WithRandomGeneratorSeed(42);
            var engine = TestingEngine.Create(cfg, () => Exercise(unsafeCode));
            engine.Run();
            var report = engine.TestReport;
            var bugs = report.BugReports.ToArray();
            if (!unsafeCode && report.NumOfFoundBugs != 0)
                throw new Exception("Clean candidate has a bug: " + string.Join("\n", bugs));
            if (unsafeCode && (report.NumOfFoundBugs == 0 || !bugs.Any(b => b.Contains("LEDGER_OVERSOLD"))))
                throw new Exception("No expected ledger violation: " + string.Join("\n", bugs));
            rows.Add(new {unsafeCode, bugs=report.NumOfFoundBugs, messages=bugs});
        }
        Console.WriteLine("RESULT " + JsonSerializer.Serialize(new {id="009-coyote", maxIterations=200, seed=42, rows}));
    }
}

