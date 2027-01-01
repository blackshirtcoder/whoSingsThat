#!/bin/bash
# Runs as root from the transient rollback unit. Never replace the saved
# prototype or touch the production WST service, state or recordings.
set -euo pipefail
cd /run/mp-eval-ingress
test -f armed
override=/run/systemd/system/mp-https.service.d/90-mp-eval.conf
if test -e "$override"; then
    cmp -s "$override" 90-mp-eval.conf
    rm -- "$override"
fi
systemctl daemon-reload
if ! test -f restored; then
    systemctl restart mp-https.service
    systemctl is-active --quiet mp-https.service
    touch restored
fi
systemctl stop mp-eval.socket mp-eval.service
cmp -s original /etc/mp-https/Caddyfile
systemctl is-active --quiet mp-https.service
systemctl is-active --quiet mp-auth.socket
systemctl is-active --quiet mp-auth.service
curl --max-time 5 --fail --silent --output /dev/null --noproxy '*' \
    --unix-socket /run/mp-auth.sock -H 'X-Forwarded-Proto: https' \
    http://wxclock-ts.tail0ef8e2.ts.net/
systemctl clean --what=state mp-eval.service
if test -d /opt/mp-eval; then
    test ! -L /opt/mp-eval
    cmp -s evaluation-id /opt/mp-eval/evaluation-id
    rm -rf --one-file-system -- /opt/mp-eval
fi
mv armed completed
