#!/bin/sh
cd "$(dirname "$0")" || exit 1
[ -d node_modules/react-router-dom ] || npm ci || exit 1
echo 'Open http://127.0.0.1:4183/ in your browser. Press Ctrl+C to stop.'
npm start
