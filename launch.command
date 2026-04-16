#!/bin/bash
# =============================================================================
# Tidemark Data — One-Click Launcher (starts EVERYTHING)
# Double-click this file in Finder to launch the full platform.
# =============================================================================

cd "$(dirname "$0")"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'
BOLD='\033[1m'; RESET='\033[0m'

clear
echo ""
echo -e "${BOLD}${YELLOW}  TidemarkData — Signal Intelligence Platform${RESET}"
echo -e "  ${CYAN}Long/Short Equity Edition${RESET}"
echo ""
echo "  ──────────────────────────────────────────────"
echo ""

# ---------------------------------------------------------------------------
# Python check
# ---------------------------------------------------------------------------
PYTHON=""
for cmd in python3 python; do
  if command -v $cmd &>/dev/null; then
    VER=$($cmd --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    MAJ=$(echo $VER | cut -d. -f1); MIN=$(echo $VER | cut -d. -f2)
    if [ "$MAJ" -ge 3 ] && [ "$MIN" -ge 9 ]; then PYTHON=$cmd; break; fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "  ERROR: Python 3.9+ not found."
  echo "  Install from https://www.python.org/downloads/ then try again."
  read -p "  Press Enter to close..."; exit 1
fi
echo -e "  ${GREEN}✓ Python:${RESET} $($PYTHON --version)"

# ---------------------------------------------------------------------------
# Node / npm check
# ---------------------------------------------------------------------------
if ! command -v npm &>/dev/null; then
  echo -e "  ${YELLOW}⚠ npm not found — frontend won't start.${RESET}"
  echo "    Install Node.js from https://nodejs.org/ for the landing page."
  HAS_NODE=0
else
  echo -e "  ${GREEN}✓ Node:${RESET} $(node --version)"
  HAS_NODE=1
fi

# ---------------------------------------------------------------------------
# Install Python packages if needed
# ---------------------------------------------------------------------------
if ! $PYTHON -c "import fastapi, uvicorn, anthropic" 2>/dev/null; then
  echo ""
  echo "  Installing Python packages (one-time, ~30 seconds)..."
  PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 $PYTHON -m pip install -r backend/requirements.txt -q
fi
echo -e "  ${GREEN}✓ Python packages ready${RESET}"

# ---------------------------------------------------------------------------
# Create .env if missing
# ---------------------------------------------------------------------------
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo -e "  ${YELLOW}✓ Created .env — add your ANTHROPIC_API_KEY for the AI Data Lab${RESET}"
fi

# ---------------------------------------------------------------------------
# Seed DB on first run
# ---------------------------------------------------------------------------
if [ ! -f "data/tidemark.db" ]; then
  echo ""; echo "  Setting up database (first run)..."
  $PYTHON scripts/seed_data.py
fi
echo -e "  ${GREEN}✓ Database ready${RESET}"

# ---------------------------------------------------------------------------
# Install frontend packages if needed
# ---------------------------------------------------------------------------
if [ "$HAS_NODE" -eq 1 ] && [ ! -d "frontend/node_modules" ]; then
  echo "  Installing frontend packages (one-time, ~30 seconds)..."
  cd frontend && npm install -q && cd ..
  echo -e "  ${GREEN}✓ Frontend packages installed${RESET}"
fi

# ---------------------------------------------------------------------------
# Start everything
# ---------------------------------------------------------------------------
echo ""
echo "  ──────────────────────────────────────────────"
echo ""
echo -e "  ${BOLD}${GREEN}Starting Tidemark Data...${RESET}"
echo ""

# Start frontend in background (if available)
if [ "$HAS_NODE" -eq 1 ]; then
  cd frontend && npm run dev &>/tmp/tidemark_frontend.log &
  FRONTEND_PID=$!
  cd ..
fi

# Give frontend a moment to bind its port
sleep 2

# Open browser tabs
open "http://localhost:3000" 2>/dev/null &   # Landing page
sleep 1
open "http://localhost:8000/docs" 2>/dev/null &  # API docs

echo -e "  ${BOLD}Landing page:${RESET}  http://localhost:3000"
echo -e "  ${BOLD}API docs:${RESET}      http://localhost:8000/docs"
echo -e "  ${BOLD}Health check:${RESET}  http://localhost:8000/health"
echo ""
echo -e "  ${CYAN}Press Ctrl+C to stop everything${RESET}"
echo ""
echo "  ──────────────────────────────────────────────"
echo ""

# Trap Ctrl+C to kill frontend too
cleanup() {
  echo ""; echo "  Shutting down..."
  [ -n "$FRONTEND_PID" ] && kill $FRONTEND_PID 2>/dev/null
  kill $(lsof -ti:3000) 2>/dev/null
  exit 0
}
trap cleanup INT TERM

# Start API in foreground (keeps this window alive)
$PYTHON -m backend.api.main
