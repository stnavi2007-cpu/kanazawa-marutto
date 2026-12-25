#!/bin/bash
# 金沢弁の関所：通らなければ push させない（.git/hooks/pre-push にコピーして使う）
cd "$(git rev-parse --show-toplevel)"
if command -v xvfb-run >/dev/null 2>&1 && [ -x /usr/bin/WebKitWebDriver ]; then
  xvfb-run -a python3 tools/ben_gate.py index.html >/tmp/ben_gate_last.txt 2>&1; st=$?
else
  python3 tools/ben_gate.py index.html --static >/tmp/ben_gate_last.txt 2>&1; st=1
fi
grep -v -E 'agent-proxy|gstatic|googletag|allowed|README|If a host' /tmp/ben_gate_last.txt | tail -30
if [ "$st" != "0" ]; then echo "⛔ 金沢弁の関所を通っていないため push を止めました（tools/ben_gate.py）"; exit 1; fi
exit 0
