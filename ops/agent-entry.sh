#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$HOME/.omp/agent"
cp /control/models.yml "$HOME/.omp/agent/"
git config --global user.name 'OMP-X Bot'
git config --global user.email '41898282+github-actions[bot]@users.noreply.github.com'
# Loopback only. Forward HTTP bytes to the model-specific socket on the host.
node -e '
const net = require("node:net");
net.createServer(client => {
  const socket = net.connect("/control/gateway.sock");
  socket.on("error", () => client.destroy());
  client.on("error", () => socket.destroy());
  client.pipe(socket).pipe(client);
}).listen(9147,"127.0.0.1",()=>require("node:fs").writeFileSync("/tmp/ready","1"));' &
until test -e /tmp/ready; do kill -0 "$!"; sleep 0.05; done
cp /opt/agent/node_modules/@oh-my-pi/pi-natives-linux-x64/pi_natives.linux-x64.node packages/natives/native/
export MAGPIE_API_KEY=local-relay
exec omp --no-session --offline --auto-approve --print --wait-async --mode json \
  --append-system-prompt /control/task.md --model "magpie/$1" < /control/input.json
