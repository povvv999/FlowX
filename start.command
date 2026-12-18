#!/bin/bash
# FlowX for Mac: double-click to start the dashboard, then keep this window open (Ctrl+C or close it to stop).
cd "$(dirname "$0")"
(sleep 2; open http://127.0.0.1:8765) &
.venv/bin/python app.py
