@echo off
title SlideBEAM - PPT Controller
color 0A
echo.
echo  ============================================
echo   SlideBEAM PPT Controller - Starting...
echo  ============================================
echo.
echo  Installing required packages...
pip install flask pyautogui qrcode pillow -q
echo.
echo  Launching SlideBEAM...
python slidebeam.py
pause
