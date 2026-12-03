# Demo-spec act8 — test suite size + benchmark results (from cached runs).

Output output/act8-tests-benchmark.mp4

Set Theme "Catppuccin Mocha"
Set FontSize 18
Set Width 1600
Set Height 900
Set Padding 20
Set TypingSpeed 60ms
Set Shell "bash"

Hide
Type 'export MALCOLM_URL="${MALCOLM_URL:-https://localhost}"'
Enter
Type 'cd ~/_workspace/50.projects/31.SMART_malcolm'
Enter
Sleep 200ms
Show

Type '# Test surface — HITL resume, checkpoint resume, e2e workflows, fallback routing'
Enter
Sleep 1500ms
Type 'ls api/project/ai/tests/test_*.py | nl'
Enter
Sleep 7s

Type 'clear'
Enter
Type '# 310 passed, 7 skipped on the M3 acceptance gate run'
Enter
Sleep 1500ms
Type 'wc -l api/project/ai/tests/test_*.py | tail -5'
Enter
Sleep 5s

Type 'clear'
Enter
Type '# P7.1 acceptance gate — 14-query benchmark, two runs cached'
Enter
Sleep 1500ms
Type `tail -2 api/project/ai/tests/benchmark_results/results.jsonl | jq '{model, route_score, param_score, total, avg_ms}'`
Enter
Sleep 10s
