#!/bin/bash 
source venv/bin/activate
sudo $(which python) app.py
deactivate
