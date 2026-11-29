#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "=========================================="
echo " 算术大冒险 - Android APK 一键构建"
echo "=========================================="
node scripts/build-apk.js "$@"
