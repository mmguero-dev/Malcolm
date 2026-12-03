# Demo-spec act1 — architecture & motivation, terminal-rendered.
# Scrolls AI_BRANCH_OVERVIEW.md + ADR-007 with bat.

Output output/act1-arch-overview.mp4

Set Theme "Catppuccin Mocha"
Set FontSize 17
Set Width 1600
Set Height 900
Set Padding 20
Set TypingSpeed 50ms
Set Shell "bash"

Hide
Type 'export MALCOLM_URL="${MALCOLM_URL:-https://localhost}"'
Enter
Sleep 200ms
Show

Type 'cd ~/_workspace/50.projects/31.SMART_malcolm'
Enter
Sleep 600ms

Type '# What was replaced — ADR-007 documents the deliberate override.'
Enter
Sleep 1s

Type 'bat --paging=always --style=plain docs/adr/007-langgraph-orchestrator.md'
Enter
Sleep 4s

# Page through the ADR with a few PageDowns
PageDown
Sleep 2500ms
PageDown
Sleep 2500ms
PageDown
Sleep 2500ms

Type 'q'
Sleep 600ms

Type '# Post-migration architecture diagram.'
Enter
Sleep 1s
Type 'bat --paging=always --style=plain docs/ai-integration/AI_BRANCH_OVERVIEW.md'
Enter
Sleep 3s

PageDown
Sleep 2500ms
PageDown
Sleep 2500ms
PageDown
Sleep 2500ms

Type 'q'
