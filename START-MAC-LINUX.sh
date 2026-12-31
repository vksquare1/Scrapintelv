#!/bin/sh
cd "$(dirname "$0")" || exit 1
echo 'Open http://127.0.0.1:4183/ in your browser. Local fictional fixture only.'
node src/server.mjs
