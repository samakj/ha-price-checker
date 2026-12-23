# Development

## Setting up (do this first)

The command line tool and the tests both use parts of Home Assistant, so
they need Home Assistant installed in a Python virtual environment. Running
them with your system's Python gives
`ModuleNotFoundError: No module named 'homeassistant'`.

You need Python 3.12 or newer (`python3 --version`). On Debian and Ubuntu,
also install the `venv` module: `sudo apt install python3-venv`.

Run these once, from the repository root:

```bash
# 1. Create a virtual environment in the .venv folder.
python3 -m venv .venv

# 2. Activate it.
source .venv/bin/activate

# 3. Install Home Assistant, the test tools and the integration's
#    requirements. This takes a few minutes.
pip install -r requirements_development.txt
```

Check that it worked:

```bash
python scripts/check_price.py list
```

**Each time you open a new terminal**, activate the environment again with
`source .venv/bin/activate` before running the tool or the tests. Your
prompt shows `(.venv)` while it is active. To leave it, run `deactivate`.
Alternatively, skip activating and call its Python directly:
`.venv/bin/python scripts/check_price.py list`.

Which Home Assistant version is installed depends on your Python version:
Python 3.12 gets Home Assistant 2025.1, the oldest version the integration
supports. Newer Home Assistant releases need Python 3.13.

### If something goes wrong

| Problem                                                                                   | Fix                                                                                                                                                |
| ----------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `No module named 'homeassistant'`                                                         | The environment is not active. Run `source .venv/bin/activate`, or use `.venv/bin/python`.                                                         |
| `No module named 'custom_components'`                                                     | Run the command from the repository root, not from inside `scripts/` or `docs/`.                                                                   |
| `The virtual environment was not created successfully because ensurepip is not available` | Install the venv module: `sudo apt install python3-venv`, delete `.venv`, and start again.                                                         |
| `TypeError: Channel.getaddrinfo() takes 3 positional arguments` on every `check`          | The environment was made with an older requirements file. Run `pip install -r requirements_development.txt` again; it pins a compatible `pycares`. |

## Command line tool

`scripts/check_price.py` runs a retailer outside Home Assistant, using the
integration's own retailer classes and scraper. Run it from the repository
root with the environment active (see [Setting up](#setting-up-do-this-first)).

```bash
# Every retailer, its locales, host names and currencies.
python scripts/check_price.py list

# Fetch product pages from the shop. Several items on one site share a
# session and are paced like the integration paces them.
python scripts/check_price.py check https://www.amazon.de/dp/B0ABCDEFGH
python scripts/check_price.py check --retailer amazon --locale de --item B0ABCDEFGH --item B0ZZZZZZZZ

# Keep the fetched pages, and show every request made.
python scripts/check_price.py --verbose check https://www.amazon.de/dp/B0ABCDEFGH --save-html

# Parse a page saved to a file. No network is used.
python scripts/check_price.py parse pages/amazon_de_B0ABCDEFGH.html --retailer amazon --locale de

# Pages listing several variants need the item, to pick the right one.
python scripts/check_price.py parse pages/barnes_and_noble_us_9798217118748.html --retailer barnes_and_noble --locale us --item 9798217118748
```

For each item, `check` prints the product address and whether
`build_item_url` and `parse_url` agree ("Address check"). It then prints the
price, currency, availability and product name, or the error.

| Option                    | Effect                                                                                                                                                                                                       |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `--fast`                  | Skips the warm up and navigation pauses. Quicker, but more likely to get you blocked.                                                                                                                        |
| `--save-html [DIRECTORY]` | Saves each fetched page as `<retailer>_<locale>_<item>.html` (`.json` for API retailers), ready for `parse` or a test. Without a directory, pages go in the repository's `pages/` folder, which git ignores. |
| `--verbose`               | Logs every request, its status and the browser profile used. Put it before the command.                                                                                                                      |

Without `--fast`, each pause shows a countdown, for example
`Waiting 42 seconds before the next page...`. The first item on a site
waits 4 to 12 seconds after the home page loads; each later item on the same
site waits until 20 to 75 seconds have passed since the previous page. The
countdown is written to standard error, so redirecting the results
(`> results.txt`) keeps them free of it.

The exit status is 0 when every item was read, 1 when any failed and 2 for
mistakes in the arguments.

### Retailers that need API keys

eBay, Etsy, Best Buy and Kroger are read through their APIs (see the
README's "Retailers that need API keys" for getting keys). `check` reads
their keys from environment variables named
`PRICE_CHECKER_<RETAILER>_<KEY>`; `list` shows the names for each retailer.
Missing ones are named in the error. For example:

```bash
export PRICE_CHECKER_EBAY_CLIENT_ID=...
export PRICE_CHECKER_EBAY_CLIENT_SECRET=...
python scripts/check_price.py check https://www.ebay.co.uk/itm/123456789012 --save-html
python scripts/check_price.py parse pages/ebay_uk_123456789012.json --retailer ebay --locale uk
```

API requests have no pauses, so `--fast` makes no difference to them.

Each `check` run starts a new session, so it always loads the home page
first. Running it many times in a row looks unusual to a shop; once you have
a page, use `parse`.

## Retailer survey

`scripts/survey_retailers.py` checks a list of shops to see which ones serve
their pages to plain requests and which block them, and which bot
protection each uses. It does not use the retailer classes, so it works for
shops the integration does not support yet.

```bash
python scripts/survey_retailers.py
python scripts/survey_retailers.py --only Argos "John Lewis" --json survey.json
python scripts/survey_retailers.py --country US DE FR
```

The results, what they mean, and how protection is recognised are in
[retailer_survey.md](retailer_survey.md).

## Copying to a Home Assistant server

`scripts/deploy.sh` copies the integration to a server with rsync over SSH:

```bash
scripts/deploy.sh user@homeassistant.local --dry-run # show what would change
scripts/deploy.sh user@homeassistant.local
```

It replaces the contents of `/config/custom_components/price_checker` and
touches nothing else. If the configuration folder is somewhere else, or SSH
uses another port, set `CONFIGURATION_FOLDER` or `SSH_PORT`. The server needs
SSH access and rsync. Restart Home Assistant afterwards.

## Running the tests

With the environment active (see [Setting up](#setting-up-do-this-first)),
from the repository root:

```bash
python -m pytest
```

To test against a particular Home Assistant release, install the matching
`pytest-homeassistant-custom-component` version, which brings that release
with it.

| File                        | Covers                                                                                                                                   |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `tests/test_retailers.py`   | Price text parsing, address matching and page parsing for every retailer. No Home Assistant needed.                                      |
| `tests/test_scraper.py`     | Session sharing, warm up, `Referer` chain, pacing, block back off and missing pages, against a small web server on `localhost`.          |
| `tests/test_check_price.py` | The command line tool: listing, parsing saved pages, checking with a mocked fetch, and argument mistakes.                                |
| `tests/test_integration.py` | Adding items, options, scheduled checks, minimum price, failures, restart restore, the refresh action and button. The scraper is mocked. |

Notes:

- The tests use `hass` as a parameter name because the Home Assistant test
  plugin provides its fixture under that name.
- Scheduled checks run as background tasks, so the integration tests wait
  with `hass.async_block_till_done(wait_background_tasks=True)`.
- `tests/conftest.py` starts the DNS library's long lived thread before the
  tests, because the plugin fails any test that leaves a new thread behind.

## Formatting

[dprint](https://dprint.dev/) formats every Python, Markdown, JSON and YAML
file in the project with one command. It is installed with the other
development requirements. From the repository root:

```bash
dprint fmt     # rewrite every file that is not formatted
dprint check   # only report them, for example before sharing a change
```

The settings are in `dprint.json`. Each language is handled by a plugin,
pinned to a version there; dprint downloads them on first use.

| Files    | Plugin                            | Settings                                   |
| -------- | --------------------------------- | ------------------------------------------ |
| Python   | Ruff's formatter (`@dprint/ruff`) | Lines up to 120 characters, 4 space indent |
| Markdown | `@dprint/markdown`                | Prose line breaks kept as written          |
| JSON     | `@dprint/json`                    | 2 space indent                             |
| YAML     | `dprint-plugin-yaml`              | 2 space indent                             |

The `.venv`, `pages` and cache folders are skipped. Markdown tables are
padded so their columns line up; after editing a table, run `dprint fmt`
rather than lining it up by hand.

To update the plugins, run `dprint config update`.

## Linting and type checking

[Ruff](https://docs.astral.sh/ruff/) lints the Python code and
[mypy](https://mypy.readthedocs.io/) type checks it. Both are installed with
the development requirements, and both are set up in `pyproject.toml`.

```bash
ruff check .        # report problems
ruff check --fix .  # fix the ones Ruff can fix safely
mypy                # type check custom_components, scripts and tests
```

- **Ruff** runs the pycodestyle, Pyflakes, import order, bugbear, pyupgrade,
  simplify, Pylint, pytest and async rule sets. Imports are ordered the way
  Home Assistant orders them. The few rules turned off are listed in
  `pyproject.toml` with the reason.
- **mypy** runs in strict mode. Test functions need no annotations (they take
  pytest fixtures), but their bodies are still checked.

To skip one finding, put `# noqa: RULE` (Ruff) or `# type: ignore[code]`
(mypy) on the line, with a comment saying why.

## How the checks are enforced

The scripts in `scripts/` run one check each and exit with an error if it
fails. They use the tools in `.venv` if it exists, otherwise those on your
PATH.

| Script                        | Runs           |
| ----------------------------- | -------------- |
| `scripts/check_formatting.sh` | `dprint check` |
| `scripts/lint.sh`             | `ruff check .` |
| `scripts/type_check.sh`       | `mypy`         |

- **GitHub:** `.github/workflows/checks.yml` installs the development
  requirements and runs all three scripts on every push and pull request.
  Each step runs even if an earlier one failed, so one run reports
  everything.
- **Claude Code agents:** `.claude/settings.json` adds a Stop hook that runs
  `.claude/hooks/run_checks.sh` at the end of every agent turn. It applies
  `ruff check --fix` and `dprint fmt`, then runs the three scripts. Anything
  still failing goes back to the agent to fix. If the tools are not
  installed, it only warns. Review or turn it off with `/hooks`.
- **Tests:** `tests/test_formatting.py` runs `dprint check`, so the test
  suite also fails while any file is unformatted.

## Trying it in Home Assistant

Copy or link `custom_components/price_checker` into your Home Assistant
`config/custom_components` folder and restart. To see every request the
scraper makes, add to `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.price_checker: debug
```

To add one example item per retailer (listed in `scripts/example_items.txt`)
to a server, create a long-lived access token in Home Assistant (your profile
→ **Security**) and an area called "Test", then run:

```bash
python scripts/add_example_items.py http://homeassistant.local:8123
```

It asks for the token, adds each item as the "Add integration" form does, and
puts its device in the area. Items that are already there are left alone, so
it can be run again. Retailers whose API keys are not saved are skipped.
