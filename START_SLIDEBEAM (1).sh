#!/bin/bash
echo ""
echo "============================================"
echo " SlideBEAM PPT Controller - Starting..."
echo "============================================"
echo ""
echo "Installing required packages..."
pip3 install flask pyautogui qrcode pillow -q
echo ""
echo "Launching SlideBEAM..."
python3 slidebeam.py
