# MemeBank

MemeBank is a website built on top of Flask to deliver an exceptional meme sharing experience for users!
It allows users to share and browse memes. Users can then like memes to share their thoughts and feelings.

## How To Run

To run the package you must install the dependencies using:

```shell
pip install -r requirements.txt
```

Infinite scroll and like updates use [flask-fragments](https://github.com/azaher-teachx/flask-fragments) (pinned in `requirements.txt` from GitHub; it is not on PyPI).

### Running the Development Web Server

1. Install the project dependencies using the command above.
2. Create a .env file in the root of the repository following the .env.example present in the repository.
3. Run the `app.py` in the root of the repository.
4. Navigate to `http://127.0.0.1:5000` in any web browser.

Set `FLASK_ENV=production` (and a strong `SECRET_KEY`) to run with production cookie and debug settings.

### Running Unit Tests

1. Install the development dependencies with `pip install -r requirements.dev.txt` (includes `coverage` and the packages from `requirements.txt`).
2. Run the `run_tests.py` in the root of the repository.
3. It will use coverage to analyse the code coverage of the unit tests and provide a html report in the `htmlcov` directory.

### Running Playwright End-to-End Tests

The `e2e/` suite covers most user-facing flows in a real Chromium browser (pytest + pytest-playwright). Each test gets an isolated temporary database and upload directory.

```shell
pip install -r requirements.dev.txt
python -m playwright install --with-deps chromium
pytest e2e
```

Or use the helper script:

```shell
./scripts/run_e2e.sh
```

Useful options:

```shell
pytest e2e -q                     # quiet summary
pytest e2e/test_auth.py -k login  # one file / filter
pytest e2e --headed               # watch the browser
```

Unit tests (`run_tests.py` / `tests/`) stay separate and do not launch a browser. Legacy Selenium cases under `tests_e2e/` are not part of this suite.

### Reset All User Content

Delete `website/database/database.db` and delete all images from `website/uploads/memes` and `website/uploads/profiles`.
