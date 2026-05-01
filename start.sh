#!/bin/bash
# RTL2GDS Web Server Setup & Start Script
# Run this once to install dependencies, then it starts the server.

set -e

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   RTL2GDS Web Server - Setup & Start     ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "[ERROR] Python3 not found. Install it first:"
  echo "  sudo apt install python3 python3-pip"
  exit 1
fi

echo "[1/3] Installing Python dependencies..."
pip3 install flask flask-cors --break-system-packages 2>/dev/null || \
pip3 install flask flask-cors 2>/dev/null || \
pip install flask flask-cors

echo "[2/3] Checking OpenLane directory..."
OPENLANE_DIR="$HOME/OpenLane"
if [ ! -d "$OPENLANE_DIR" ]; then
  echo "[WARNING] ~/OpenLane not found. Make sure OpenLane is installed."
  echo "  The server will still start but flows won't run."
else
  echo "[OK] Found OpenLane at $OPENLANE_DIR"
fi

echo "[3/3] Starting server..."
echo ""
echo "  ➜  Website: http://localhost:5000"
echo "  ➜  Press Ctrl+C to stop"
echo ""

# Get the directory of this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

python3 app.py
