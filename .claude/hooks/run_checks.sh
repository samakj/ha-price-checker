#!/usr/bin/env bash
# Runs at the end of every Claude Code turn (a Stop hook, set in
# .claude/settings.json). It applies the automatic fixes (Ruff's safe fixes,
# then dprint fmt), then runs the same checks as GitHub CI: formatting,
# linting and type checking. If any check fails, it exits with code 2 so
# the output goes back to the agent, which must fix it before finishing.

project_folder="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$project_folder" || exit 0
PATH="$PWD/.venv/bin:$PATH"

hook_input="$(cat)"

missing_tools=()
for tool in dprint ruff mypy; do
    command -v "$tool" > /dev/null 2>&1 || missing_tools+=("$tool")
done
if [ ${#missing_tools[@]} -gt 0 ]; then
    echo "{\"systemMessage\": \"Checks skipped: ${missing_tools[*]} not installed. Install with: pip install -r requirements_development.txt\"}"
    exit 0
fi

ruff check --fix --quiet . > /dev/null 2>&1
dprint fmt > /dev/null 2>&1

failures=""
for check in check_formatting lint type_check; do
    if ! output="$(scripts/$check.sh 2>&1)"; then
        failures+="== scripts/$check.sh failed ==
$output

"
    fi
done

if [ -z "$failures" ]; then
    exit 0
fi

# The agent has already been sent back once this turn; report and stop, so a
# problem the agent cannot fix does not keep it in a loop.
if printf '%s' "$hook_input" | grep -q '"stop_hook_active": *true'; then
    echo '{"systemMessage": "Checks still fail. Run scripts/check_formatting.sh, scripts/lint.sh and scripts/type_check.sh to see why."}'
    exit 0
fi

{
    echo "The formatting, lint or type checks failed after the automatic fixes. Fix these, then finish:"
    echo
    printf '%s' "$failures"
} >&2
exit 2
