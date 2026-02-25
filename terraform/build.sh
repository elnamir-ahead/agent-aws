#!/bin/bash
# Build Lambda deployment package with dependencies.
# Run from project root: ./terraform/build.sh

set -e
cd "$(dirname "$0")/.."
OUTPUT="$PWD/terraform/lambda_package.zip"
BUILD_DIR=$(mktemp -d)
trap "rm -rf $BUILD_DIR" EXIT

echo "Installing dependencies..."
pip install -r requirements.txt -t "$BUILD_DIR" --quiet

echo "Copying source..."
cp -r lambda core "$BUILD_DIR/"

echo "Creating zip..."
cd "$BUILD_DIR"
zip -rq "$OUTPUT" .

echo "Created $OUTPUT ($(du -h "$OUTPUT" | cut -f1))"
