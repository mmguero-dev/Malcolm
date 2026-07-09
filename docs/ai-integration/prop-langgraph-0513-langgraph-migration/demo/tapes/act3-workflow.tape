# Demo-spec act3 — multi-step workflow run.

Output output/act3-workflow.mp4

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

Type '# Five investigation workflows ship: alert_triage, investigate_alert, etc.'
Enter
Sleep 1s
Type 'cat api/project/ai/config/workflows/alert_triage.yml | head -30'
Enter
Sleep 6s

Type 'clear'
Enter

Type `curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/workflow \`
Enter
Type `  -H 'Content-Type: application/json' \`
Enter
Type `  -d '{"workflow":"alert_triage"}' | jq '.steps[] | {goal, tool, result_summary}'`
Enter
Sleep 12s
