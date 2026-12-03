# Demo-spec act2-5 — HITL /confirm flow.

Output output/act2-confirm-hitl.mp4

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

# Scene 1 — fire the destructive /ask
Type `curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \`
Enter
Type `  -H 'Content-Type: application/json' \`
Enter
Type `  -d '{"query":"export pcap for community id 1:abc=="}' | jq`
Enter
Sleep 5s

# Scene 2 — capture thread_id
Type `TID=$(curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/ask \`
Enter
Type `  -H 'Content-Type: application/json' \`
Enter
Type `  -d '{"query":"export pcap for community id 1:abc=="}' | jq -r .thread_id)`
Enter
Sleep 3s
Type `echo "paused thread: $TID"`
Enter
Sleep 2s

# Scene 3 — resume with modifications
Type `curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \`
Enter
Type `  -H 'Content-Type: application/json' \`
Enter
Type `  -d "{\"thread_id\":\"$TID\",\"approve\":true,\"modifications\":{\"date\":\"-2\"}}" | jq`
Enter
Sleep 5s

# Scene 4 — second /confirm → 409 already_resolved
Type `# Second confirm on same thread — race-guard returns 409`
Enter
Sleep 1500ms
Type `curl -sk -u "$MALCOLM_USER:$MALCOLM_PASSWORD" -X POST $MALCOLM_URL/mapi/ai/v1/confirm \`
Enter
Type `  -H 'Content-Type: application/json' \`
Enter
Type `  -d "{\"thread_id\":\"$TID\",\"approve\":true}" -w '\nHTTP %{http_code}\n' | jq`
Enter
Sleep 5s
