# Demo-spec act7 — YAML plug-and-play.

Output output/act7-yaml-tour.mp4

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

Type '# Everything in config/ is auto-discovered by glob — drop a file, no code change.'
Enter
Sleep 1500ms

Type 'tree -L 2 api/project/ai/config | head -40'
Enter
Sleep 5s

Type 'clear'
Enter
Type '# The tool manifest is the single source of truth for the 7 UI-level tools.'
Enter
Sleep 1500ms
Type 'bat --style=plain api/project/ai/config/tools/manifest.yml | head -50'
Enter
Sleep 7s
