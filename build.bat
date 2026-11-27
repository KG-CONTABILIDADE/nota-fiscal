@echo off
python -m venv .venv && call .venv\Scripts\activate
pip install -r requirements.txt
pyinstaller --onefile --name KG-NFSe --add-data "web;web" --collect-all pynfsenacional --collect-all brazilfiscalreport app.py
echo Pronto: dist\KG-NFSe.exe
