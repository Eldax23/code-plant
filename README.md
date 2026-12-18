# Code Plant 🪴

A pixel plant on your desktop that grows from your git commits. It sits above the
wallpaper and below your windows. Hover it for stats.

![Growing from seed to tree, then wilting](docs/stages.png)

- **Grows** with every day you commit (steady days beat one huge spree).
- **Blooms** for this week's commits, coloured by repo.
- **Wilts** after a day and a half without commits, bone dry at 7 days. One commit revives it.
- **Gets rained on** when a new commit lands.

## Run

Needs a Wayland compositor with layer-shell (niri, sway, Hyprland, ...), Quickshell,
Python 3, git, and `gh` logged in if you want GitHub commits.

```sh
git clone https://github.com/Eldax23/code-plant ~/Coding/code-plant
qs -p ~/Coding/code-plant
```

Start it with niri:

```kdl
spawn-sh-at-startup "exec qs -p ~/Coding/code-plant"
```

## What counts

Your commits in local repos, plus every branch of every GitHub repo you can access,
forks included. The same commit in several places counts once. Local repos are checked
every minute, GitHub every 10 minutes. Nothing is ever written to GitHub.

## Settings: `~/.config/code-plant/config.json`

| Key | Meaning |
|---|---|
| `planted` | Count commits from this date. Today's date starts from a seed. |
| `authors` | Names/emails that are you in local repos |
| `roots`, `depth` | Where to look for local repos |
| `github` | `false` to stay offline |

Size, position and frame rate are at the top of `shell.qml`. The sway pauses on battery
(`pauseOnBattery`); the plant still grows, wilts and blooms.

Test: `python3 -m unittest discover tests`. Preview all stages: `python3 tools/preview.py out.png`
(needs node and Pillow).
