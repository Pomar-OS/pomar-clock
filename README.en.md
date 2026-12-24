[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Clock

The macOS Clock: world clock, alarms that ring with the app closed, stopwatch and timer.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Relógio**).

![Clock](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/relogio-mundial.webp)

## What it does

- World Clock with light faces by day and dark faces at night; search cities by their Portuguese names
- The city list is shared with the World Clock widget in the Notification Center
- Alarms with weekdays, label, sound and Snooze (9 min); they ring even with the app closed
- Stopwatch with big digits or an analog face, laps, and the best and worst laps in color
- Timer with a draining ring, presets from 1 min to 1 h, the end time and a sound at the end
- Own sounds, generated on the computer (Sinos, Cristal, Pulso, Brisa, Aurora)

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘1 / ⌘2 / ⌘3 / ⌘4 | World Clock / Alarms / Stopwatch / Timer |
| ⌘N | new alarm |
| Space | start / stop the stopwatch |
| ⌘L | lap |
| ⌘R | reset |
| ⇧⌘A | analog or digital stopwatch |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

