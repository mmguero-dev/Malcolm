# Demo-spec act5 — defensive routing & fallback chain.

Output output/act5-fallback.mp4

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
Sleep 200ms
Show

Type 'cd ~/_workspace/50.projects/31.SMART_malcolm'
Enter
Sleep 600ms

Type '# Every model card declares its langchain provider + optional fallback chain.'
Enter
Sleep 1500ms

Type 'bat --style=plain api/project/ai/config/models/ollama-llama-3_1-8b.yml'
Enter
Sleep 8s

Type 'clear'
Enter

Type '# When primary structured_output fails, the safety branch walks the chain.'
Enter
Sleep 1500ms
Type 'rg -n "routing_attempts|fallback_chain|defensive" api/project/ai/agent/safety.py | head -20'
Enter
Sleep 6s
