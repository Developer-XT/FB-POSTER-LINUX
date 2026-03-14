#!/bin/bash
cd /home/o_o/Downloads/POST

echo "==========================================="
echo "   Facebook Auto-Poster (XFCE Edition)     "
echo "==========================================="

PROFILE_DIR="/home/o_o/Downloads/POST/chrome_profile"
mkdir -p "$PROFILE_DIR"

# Check if port 9222 is already in use
if lsof -Pi :9222 -sTCP:LISTEN -t >/dev/null ; then
    echo "[INFO] Chrome debug port 9222 is already open. Good."
else
    echo "[INFO] Starting Chrome with dedicated Automation Profile..."
    echo "[HINT] This creates a separate Chrome window just for the poster."
    
    if command -v google-chrome &> /dev/null; then
        google-chrome --remote-debugging-port=9222 --user-data-dir="$PROFILE_DIR" --remote-allow-origins=* > /dev/null 2>&1 &
    elif command -v google-chrome-stable &> /dev/null; then
        google-chrome-stable --remote-debugging-port=9222 --user-data-dir="$PROFILE_DIR" --remote-allow-origins=* > /dev/null 2>&1 &
    elif command -v chromium &> /dev/null; then
        chromium --remote-debugging-port=9222 --user-data-dir="$PROFILE_DIR" --remote-allow-origins=* > /dev/null 2>&1 &
    else
        echo "[ERROR] Could not find Chrome. Please start it manually."
    fi
    
    echo "Waiting for Chrome to initialize (7 seconds)..."
    sleep 7
fi

echo ""
echo "Activating Python environment..."
source venv/bin/activate

echo "Starting the Auto-Poster script..."
python3 autopost.py

echo ""
echo "==========================================="
echo "Process Finished. Press any key to close."
read -n 1 -s
