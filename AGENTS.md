# PythonASCIIMonsoonRiceTerminal Repository Instructions

## Scope

PythonASCIIMonsoonRiceTerminal is a single Python script, `monsoon.py`, that draws a monsoon storm over rice terraces in a terminal with 24-bit ANSI colour, plus its tests in `test_monsoon.py`. It needs Python 3.9 or later, uses only the standard library and has no build step. Do not add third-party packages, a `requirements.txt`, a packaging setup or a curses dependency unless the project owner explicitly asks.

## Behavior contracts

- The simulation is a port of the block between `SIM-START` and `SIM-END` in `ThreeJS/ThreeJSASCIIMonsoonRice/index.html`: same seed, layout and timing. If one changes, change the other. The `test_matches_the_web_page*` tests compare against fixed counts, so a change on the web page alone does not make them fail.
- `SEED` = 2028, `HORIZON` = 0.42, `NT` = 6 terraces. Heavy rain (default) uses `DROPS` = 340, light rain `DROPS_LIGHT` = 90; at most `MAX_RIPPLES` = 48 ripples, each lasting `RIPPLE_S` = 1.1 s.
- The first lightning bolt comes after 3.5 s, then every 5-12 s in heavy rain and 11-25 s in light rain.
- Keys: `R` heavy or light rain, `L` lightning, `Space` pause. Options: `--light`, `--strike`, `--t N` (seconds to run before `--frame` prints, default 6, at most 60).
- A terminal cell is two square pixels, one above the other, drawn with the ramp ` .,:-~=+*vxo%#&W@`. The last line of the terminal is the status line.
- `--frame` prints one plain-text frame and exits 0. The live mode needs a terminal on stdin and stdout; without one it exits 2 with `monsoon.py: needs an interactive terminal (use --frame for plain text)`. Bad arguments also exit 2.
- `Q`, `Esc` and `Ctrl-C` exit 0. `SIGTERM` and `SIGHUP` exit 143 and 129. Every one of these restores the terminal first: colours reset, cursor shown, alternate screen left, and the saved terminal mode put back.
- Arrow keys and other escape sequences are ignored, so they do not quit the app.
- The live mode sleeps 1/15 s between frames and follows terminal resizes.
- Keep the current look. Change it only when asked, one part at a time.

## Verification

Run the tests before committing:

```sh
python3 -B -m unittest -v   # 23 tests, about 10 seconds
python3 -B monsoon.py --frame   # exit 0, one plain-text frame
```

Run the tests in the foreground. As a shell background job (`&`) the `Ctrl-C` test fails, because background jobs ignore `SIGINT`. The tests drive the live mode in a pseudo-terminal, but they do not judge the look; ask the owner to run `python3 monsoon.py` and confirm it.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- Do not add GitHub Actions workflows.
