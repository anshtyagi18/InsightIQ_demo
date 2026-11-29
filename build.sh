#!/usr/bin/env bash
# Build script for Render deployment
set -o errexit

npm install
npm run build
pip install -r requirements.txt
