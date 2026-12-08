# screensavers

47 terminal screensavers in a single Python file: pipes, matrix, hollywood, game of life, fireworks,
mazes, sorting visualisers, black holes and more. Built for WSL, works in any Linux/macOS terminal.
No dependencies beyond Python 3 (curses is built in).

## Install

**One-liner (system-wide, needs sudo):**

```bash
curl -fsSL https://raw.githubusercontent.com/erkfuntime-lang/terminal-screensaver/main/install.sh | sudo bash
```

**Without sudo** (installs to `~/.local/bin`):

```bash
curl -fsSL https://raw.githubusercontent.com/erkfuntime-lang/terminal-screensaver/main/install.sh | sudo bash
```

**From a clone:**

```bash
git clone https://github.com/erkfuntime-lang/terminal-screensaver.git
cd screensavers
sudo make install        # or: ./install.sh
```

**With pip / pipx:**

```bash
pipx install git+https://github.com/erkfuntime-lang/terminal-screensaver.git
```

**Uninstall:**

```bash
curl -fsSL https://raw.githubusercontent.com/erkfuntime-lang/terminal-screensaver/main/install.sh | sudo bash -s -- --uninstall
# or from a clone: sudo make uninstall
```

## Usage

```bash
screensavers              # menu: pick a saver
screensavers pipes        # run one directly (name or prefix, e.g. "mandel")
screensavers -r           # random saver
screensavers -c 30        # cycle through all of them, 30s each
screensavers -a matrix    # classic mode: any key quits
screensavers -l           # list all savers
```

`saver` is installed as a short alias for `screensavers`.

### Controls

| Where | Keys |
|---|---|
| Menu | `↑/↓` select, `Enter` play, `1-9` play first nine, `PgUp/PgDn`, `Home/End`, `r` random, `c` cycle all, `q` quit |
| In a saver | `space` pause, `.` single step, `n`/`p` next/previous, `+`/`-` speed, `r` reset, `q` back |
| `life` | `g` glider, `b` burst, `c` clear, `a` colour mode (rainbow / oldest-is-hottest) |
| `wireframe` | `m` cube / tesseract |
| `sort` | `a` next algorithm |
| `automata` | `a` next rule |
| `balls` | `k` kick |
| `chaos` | `m` next shape |
| `brain` | `b` burst |

Best in a 256-colour terminal (Windows Terminal + WSL works out of the box).

## Savers

| Name | Description |
|---|---|
| `pipes` | Coloured pipes snake and turn across the screen (pipes.sh) |
| `matrix` | Falling green digital rain |
| `starfield` | Warp-speed flight through a star field |
| `fire` | Doom-style rolling flames |
| `hollywood` | Fake hacker terminal: hex dumps, logs, graphs, scopes |
| `life` | Conway's Game of Life. Never auto-resets; oldest cells shown white |
| `dvd` | Bouncing DVD logo. Wait for the perfect corner hit |
| `snow` | Gentle drifting snowfall |
| `plasma` | Shifting rainbow plasma field |
| `clock` | Big digital clock that drifts around the screen |
| `aquarium` | Fish, rising bubbles and swaying seaweed |
| `fireworks` | Rockets burst into falling sparks |
| `maze` | A maze carves itself, then floods and solves itself |
| `ant` | Langton's ants: chaos, then a highway |
| `wireframe` | Spinning 3D cube / 4D tesseract (press m to switch) |
| `tunnel` | Flying down an endless checkered tunnel |
| `sort` | Sorting algorithm visualiser (bubble, quick, heap, merge...) |
| `ripples` | Rain falling on still water |
| `boids` | Flocking birds: separation, alignment, cohesion |
| `sand` | Falling sand piles up, then drains like an hourglass |
| `dna` | Rotating DNA double helix scrolling past |
| `mandelbrot` | Zooming deeper into the Mandelbrot set |
| `skyline` | Night city: stars, moon, flickering windows, shooting stars |
| `lava` | Lava-lamp metaballs drifting and merging |
| `lightning` | Thunderstorm with forking bolts, flashes and rain |
| `spiro` | Spirograph curves drawn in rainbow ink |
| `automata` | 1D cellular automata (rule 30, 90, 110...) scrolling down |
| `orbits` | Planets orbiting a sun under real gravity, with fading trails |
| `balls` | Bouncing balls under gravity (k kicks them) |
| `radar` | Sweeping radar with fading blips |
| `ocean` | Layered rolling ocean waves |
| `decoder` | Scrambled characters resolve into hidden messages |
| `snake` | Self-playing snake that plans paths to the food |
| `pong` | Two AI paddles play endless pong |
| `galaxy` | Spinning spiral galaxy |
| `tree` | A fractal tree grows, blossoms and drops its leaves |
| `equalizer` | Fake audio spectrum with peak-hold markers |
| `fireflies` | Fireflies drift in the dark and slowly sync their flashes |
| `leaves` | Autumn leaves tumbling and swaying down |
| `hack` | Fake hacking session: commands, progress bars, cracked keys |
| `blackhole` | Matter spirals into a black hole |
| `chaos` | Chaos-game fractals: Sierpinski, polygons, Barnsley fern (m) |
| `lorenz` | The Lorenz butterfly attractor traced in rainbow |
| `pendulums` | Pendulum wave: bobs drift apart and re-align into patterns |
| `kaleidoscope` | Mirrored wanderers painting fading symmetric patterns |
| `brain` | Brian's Brain automaton: endless gliders and sparks |
| `code` | Code being typed out with syntax colours |

## Publishing your own copy

```bash
sed -i 's/YOUR_GITHUB_USER/your-username/g' README.md install.sh
git init && git add . && git commit -m "screensavers"
git branch -M main
git remote add origin https://github.com/your-username/screensavers.git
git push -u origin main
```
