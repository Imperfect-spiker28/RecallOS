#!/usr/bin/env bash
echo '### RecallOS Verification' >> "$GITHUB_STEP_SUMMARY"
pytest -q >> "$GITHUB_STEP_SUMMARY"
