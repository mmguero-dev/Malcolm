#!/usr/bin/env bash
#
# Fetch Malcolm's official test PCAPs for manual demo testing.
#
# Source: https://github.com/idaholab/Malcolm-Test-Artifacts (Apache-2.0)
# Referenced by this repo's own docs/contributing-malcolm-test.md.
#
# RUN THIS ON THE HOST RUNNING THE STACK (rlyeh), not on carcossa — the
# files need to land in that host's ./pcap/upload/ for pcap-monitor to see
# them. See docs/ai-integration/DEV_STACK.md.
#
# WHY THE FILES GET RENAMED
# -------------------------
# AUTO_TAG=true (config/upload-common.env) makes Malcolm split each PCAP's
# FILENAME on ',', '-' and '_' and turn every component into a searchable
# `tags` value. Upstream names like
# "2021-12-11-thru-13-server-activity-with-log4j-attempts.pcap" explode into
# ~10 junk tags, and "HTTP_1.pcap" splits too. Each file below is renamed to
# a small number of deliberate, greppable tags.
#
# ⚠️ NOT INCLUDED ON PURPOSE: the artifacts repo also ships live malware
# payloads (pcap/plugins/zeek-EternalSafety/wannacry.pcap, the *-detector/
# and zerologon/ trees — real WannaCry, AgentTesla, AsyncRAT, QuasarRAT,
# StrRAT C2). Those are genuinely useful for exercising Strelka, but they
# will trip host AV/EDR. Opt in deliberately; don't let a script decide.
# The log4j capture below is exploitation ATTEMPTS, not a malware binary.
#
set -euo pipefail

BASE="https://raw.githubusercontent.com/idaholab/Malcolm-Test-Artifacts/main/pcap"
DEST="${1:-./pcap/upload}"

if [[ ! -d "$DEST" ]]; then
  echo "error: '$DEST' does not exist. Run from the Malcolm repo root on the" >&2
  echo "       host running the stack, or pass the upload dir as \$1." >&2
  exit 1
fi

# tag-friendly-name  <TAB>  upstream path
FILES=$(cat <<'EOF'
smart-ctf-mixed.pcap	other/malcolm-micro-ctf.pcap
smart-dns.pcap	protocols/DNS.pcap
smart-tls.pcap	protocols/SSL.pcap
smart-ftp-files.pcap	protocols/FTP.pcap
smart-modbus-ics.pcap	protocols/Modbus.pcap
smart-log4j-attack.pcap	plugins/cve-2021-44228/2021-12-11-thru-13-server-activity-with-log4j-attempts.pcap
EOF
)

echo "Fetching Malcolm test PCAPs -> $DEST"
echo
while IFS=$'\t' read -r name path; do
  [[ -z "$name" ]] && continue
  if [[ -f "$DEST/$name" ]]; then
    echo "  skip (exists)  $name"
    continue
  fi
  echo "  downloading    $name   <- $path"
  # Download to a temp name so pcap-monitor never sees a partial file.
  curl -fL --retry 3 --progress-bar -o "$DEST/.$name.part" "$BASE/$path"
  mv "$DEST/.$name.part" "$DEST/$name"
done <<< "$FILES"

echo
echo "Done. Files in $DEST:"
ls -lh "$DEST"/*.pcap 2>/dev/null || true
cat <<'NOTE'

pcap-monitor should pick these up within ~1 minute and fan them out to
Zeek / Suricata / Arkime. Watch it with:

    docker logs -f 31smart_malcolm-pcap-monitor-1

⚠️ FILE EXTRACTION IS OFF BY DEFAULT. config/zeek.env ships
ZEEK_EXTRACTOR_MODE=none, so Zeek extracts nothing and Strelka has nothing
to scan — smart-ftp-files.pcap and the CTF capture will produce no file
artifacts. To enable (docs/file-scanning.md recommends `interesting`):

    sed -i 's/^ZEEK_EXTRACTOR_MODE=none/ZEEK_EXTRACTOR_MODE=interesting/' config/zeek.env
    docker compose up -d zeek          # NOT `restart` — see below
    docker exec 31smart_malcolm-zeek-1 printenv ZEEK_EXTRACTOR_MODE   # verify

⚠️ USE `up -d`, NOT `restart`. `docker compose restart` reuses the existing
container's config and does NOT re-read env files, so the setting silently
stays `none` while everything looks like it worked. Verified the hard way
on rlyeh 2026-07-20: after `restart`, `printenv` in the container still
reported `none`. Always confirm with the `printenv` line above rather than
trusting the restart.

That is a stack config change — decide deliberately before a recording.
NOTE
