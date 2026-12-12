@echo off
title Axon Body 3
cd /d "%~dp0"
python -m pip install -r requirements.txt
python axon_bodycam.py
pause
