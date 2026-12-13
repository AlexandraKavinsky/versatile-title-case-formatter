# Getting started

## 1. Prepare Python and the files

Install Python 3.10 or later and verify it with `python --version` (use `python3` if necessary). On Windows, the `py -3` launcher is another option. In Termux, install Python with `pkg install python` and grant storage access if needed with `termux-setup-storage`.

Download and extract the source archive. Keep the script and `rules/` directory together. Make a separate folder containing disposable copies of a few files.

## 2. Configure

Open `versatile_title_case_formatter.py` in a plain-text editor. Set `FOLDER_PATH` to the test folder using the examples in [configuration](configuration.md). Choose a [pattern](patterns.md), language and allowed extensions. Leave `DRY_RUN = True`. Save the file.

## 3. Preview

Open a terminal in the extracted directory and run:

```sh
python versatile_title_case_formatter.py
```

Review the summary and the timestamped `.log` report in `logs/`. The preview writes logs but does not rename input files. Resolve unexpected names, ambiguous matches and conflicts before proceeding.

## 4. Apply

Set `DRY_RUN = False` and run the same command. Verify the resulting names. Keep a separate backup of important files. Run only one instance per input tree and prevent other programs from moving or modifying those files during execution.

See [results](understanding-results.md) for errors and recovery guidance.
