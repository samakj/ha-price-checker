# Notes for agents

- Do not abbreviate words in the code base.
- Before finishing each prompt, run `dprint fmt` and `ruff check --fix .`, then make sure these pass:
  `scripts/check_formatting.sh`, `scripts/lint.sh` and `scripts/type_check.sh`. See "How the checks are enforced" in
  `docs/development.md`.
