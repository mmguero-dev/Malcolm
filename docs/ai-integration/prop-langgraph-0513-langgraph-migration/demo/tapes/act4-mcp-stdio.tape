# Demo-spec act4 — MCP server transports.

Output output/act4-mcp-stdio.mp4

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

Type '# Two MCP servers, two transports: stdio for external clients, HTTP for in-compose.'
Enter
Sleep 1500ms
Type 'cat api/project/ai/mcp/README.md | head -40'
Enter
Sleep 8s

Type 'clear'
Enter

Type '# The launcher: one process, two transports, two servers'
Enter
Sleep 1s
Type 'docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --help'
Enter
Sleep 7s

Type 'clear'
Enter
Type '# Server registry — same tool definitions used by stdio AND HTTP'
Enter
Sleep 1s
Type 'docker exec 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers --list'
Enter
Sleep 5s
