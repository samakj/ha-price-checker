#!/usr/bin/env bash
# Tests every retailer against its real shop: runs scripts/check_price.py once
# per retailer with an example item, then prints a summary.
#
#   scripts/test_retailers.sh               every retailer (takes several minutes)
#   scripts/test_retailers.sh wickes ikea   only these retailers
#
# Retailers that need API keys are skipped until their environment variables
# are set ("python scripts/check_price.py list" shows the names). eBay and Etsy
# listings end, so they also need the number of a current listing:
#
#   EBAY_ITEM=123456789012 ETSY_ITEM=1234567890 scripts/test_retailers.sh ebay etsy
#
# The exit status is 0 when no tested retailer failed, and 1 otherwise.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PATH="$PWD/.venv/bin:$PATH"

# Listings given in environment variables fill in the lines that have no item.
retailers="$(sed -e '/^#/d' -e "s/^ebay uk\$/& ${EBAY_ITEM:-}/" -e "s/^etsy global\$/& ${ETSY_ITEM:-}/" scripts/example_items.txt)"

for wanted in "$@"; do
    if ! grep -q "^$wanted " <<< "$retailers"; then
        echo "error: no example item for retailer '$wanted'" >&2
        exit 2
    fi
done

output_file="$(mktemp)"
trap 'rm -f "$output_file"' EXIT
trap 'exit 130' INT

summary=""
passed=0
failed=0
skipped=0

while read -r name locale item <&3; do
    [ -n "$name" ] || continue
    if [ $# -gt 0 ] && [[ " $* " != *" $name "* ]]; then
        continue
    fi

    echo "=== $name ==="
    if [ -z "$item" ]; then
        variable="${name^^}_ITEM"
        echo "  Skipped: set $variable to a current listing number"
        echo
        summary+="⏭️  $name: skipped, $variable is not set"$'\n'
        skipped=$((skipped + 1))
        continue
    fi

    python scripts/check_price.py check --retailer "$name" --locale "$locale" --item "$item" | tee "$output_file"
    status=${PIPESTATUS[0]}

    if [ "$status" -eq 2 ]; then
        # The tool did not contact the shop: API keys are missing, or the
        # line above is wrong. It has printed which.
        if python scripts/check_price.py list | grep -A 2 "(name: $name)" | grep -q "Needs API keys"; then
            summary+="⏭️  $name: skipped, see the message above (API keys?)"$'\n'
            skipped=$((skipped + 1))
        else
            summary+="❌ $name: the example item was not accepted"$'\n'
            failed=$((failed + 1))
        fi
    elif [ "$status" -ne 0 ]; then
        reason="$(sed -n 's/^  Error: *//p' "$output_file" | head -n 1)"
        summary+="❌ $name: ${reason:-stopped unexpectedly, see above}"$'\n'
        failed=$((failed + 1))
    elif grep -q "^  Price: *none found" "$output_file"; then
        summary+="❌ $name: the page was read but has no price (out of stock?)"$'\n'
        failed=$((failed + 1))
    else
        price="$(sed -n 's/^  Price: *//p' "$output_file")"
        currency="$(sed -n 's/^  Currency: *//p' "$output_file")"
        summary+="✅ $name: $price $currency"$'\n'
        passed=$((passed + 1))
    fi
done 3<<< "$retailers"

echo "=== Summary ==="
printf '%s' "$summary"
echo
echo "$passed passed, $failed failed, $skipped skipped"
[ "$failed" -eq 0 ]
