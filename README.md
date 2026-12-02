# Proad

**Turn a short description into a circuit board design you can view, edit, and check.**

Proad is a prototype design assistant for small temperature sensor boards. Describe the board's size, connector position, and mounting holes in plain English. Proad draws the circuit, places the electronic parts, connects them, and uses KiCad to check the result.

A **printed circuit board (PCB)** holds electronic components and connects them with copper paths. Proad creates the digital design and manufacturing files; it does not manufacture the physical board.

[![Proad homepage showing the Codex for circuit boards headline and the recorded repair preview.](docs/homepage.png)](https://proad-demo.onrender.com/)

[Explore the sample files](example-output/) · [Run it locally](#run-it-locally) · [See the supported designs](#what-can-it-design)

## A 90-second judging demo

| Time | What to show |
| --- | --- |
| 0–20 s | Toggle **First attempt** and **After repair** on the homepage. Point to the stationary screw hole while the resistor moves 1.52 mm. This recorded run used the built-in repair rule. |
| 20–40 s | Select **Try a live run**, then **Revise board**. Ask the judge which edge should face the cable. Start a revision of the sample with a different connector edge or size. |
| 40–70 s | Follow the live activity. When the run finishes, compare the previous and revised boards and read the measured connector edge, outline, and hole centers. If the run takes longer, explain the checks as they finish. |
| 70–90 s | Open the verification report. Download and extract the board package, then open the project in KiCad to inspect the editable layout. |

Each revision generates a new board from the preceding design’s requirements and preserves the mounting pattern. On a run that makes a repair, the result identifies the built-in rule or local model that selected the move. The recorded video is available under **Watch the 95-second demo**.

## From an idea to a board

Start with a brief like this:

> Design a two-layer, 3.3 V I²C temperature sensor board no larger than 30 × 25 mm. Put a four-pin connector on the right edge and add two mounting holes.

| Step | What Proad does | What that means |
| --- | --- | --- |
| **Design** | Creates a schematic and places the parts. | Draws which parts connect to each other, then arranges them on the board. |
| **Route** | Routes the copper connections. | Finds paths for the electrical connections between the parts. |
| **Verify** | Runs KiCad checks and checks the requested geometry and circuit connections. | Looks for electrical and layout problems and confirms the board matches the supported brief. |
| **Export** | Publishes the design package after the checks pass. | Gives you editable files, a parts list, a preview, and manufacturing files. |

In the browser workspace, you can follow progress, inspect the preview and check results, stop a run, and download a successful design.

## See a real repair

In the included example, KiCad found that a resistor's reserved placement area overlapped a mounting hole's reserved area. Proad used that report to move the resistor, reconnect the board, and check it again.

| Before repair | After repair |
| --- | --- |
| ![Initial layout, rejected because resistor R1's placement area overlapped mounting hole H1's placement area.](example-output/before.svg) | ![Repaired layout after Proad moved resistor R1 away from mounting hole H1 and rerouted the connections.](example-output/board.svg) |
| First attempt: overlap detected near R1 and H1. | Second attempt: repaired layout passed the checks. |

The [sample verification report](example-output/verification.json) records **zero electrical violations and zero layout violations**, with the outline, two copper layers, connector position, mounting holes, and circuit connections all passing. The [audit trail](example-output/audit.jsonl) records the tool calls and repair.

**Passing these software checks does not establish that the hardware works.** The board has not been fabricated or electrically tested.

## What can it design?

Proad currently supports one family of boards, built around the **DS1621 temperature sensor**. It is useful for exploring this workflow and generating variations of that supported circuit.

| Feature | Supported options |
| --- | --- |
| Purpose | Measure temperature using a DS1621 sensor |
| Power | 3.3 V |
| Connection | Four-pin I²C header; I²C is how the sensor communicates with another device |
| Connector position | Left or right edge |
| Board size | 28–30 mm wide and 23–25 mm tall |
| Copper layers | Two |
| Mounting holes | Two 2.7 mm holes, on either diagonal |

Use the example brief as a starting point and change the supported dimensions, connector edge, or mounting-hole diagonal. The brief parser accepts a limited set of wording and rejects unsupported instructions. Other circuits require additional validated part catalogs and circuit-generation logic.

For the sensor's pin descriptions and operating limits, see the [DS1621 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/DS1621.pdf).

## What do you get?

You can inspect the [included sample output](example-output/) without installing anything.

| Output | What it is for | Sample |
| --- | --- | --- |
| Board preview | See the layout in a browser. | [board.svg](example-output/board.svg) |
| Editable KiCad files | Open and change the circuit diagram and board layout in KiCad. | [Project](example-output/proad.kicad_pro), [schematic](example-output/proad.kicad_sch), [board](example-output/proad.kicad_pcb) |
| Bill of materials (BOM) | See the list of electronic parts. | [bom.csv](example-output/bom.csv) |
| Gerbers and drill file | Describe the board layers and holes for a board manufacturer. | [fabrication/](example-output/fabrication/) |
| Verification reports | Inspect the checks and measured board dimensions. | [Summary](example-output/verification.json), [electrical checks](example-output/erc.json), [layout checks](example-output/drc.json) |
| Audit trail | Follow what happened during the run, including rejected attempts. | [audit.jsonl](example-output/audit.jsonl) |

Failed or stopped runs retain their logs without publishing a fabrication package.

## Run it locally

The setup below is for someone comfortable installing software and running terminal commands. Once it is running, you use Proad through a browser.

### 1. Install the requirements

Use **Linux or Windows Subsystem for Linux (WSL)** with **Python 3.10+** and **KiCad 9**, including its Python PCB bindings and libraries. The project was tested on Debian 13 with KiCad 9.0.2.

On Debian 13:

```sh
sudo apt install python3 kicad kicad-symbols kicad-footprints kicad-templates
```

Confirm that both KiCad interfaces are available:

```sh
/usr/bin/python3 -c 'import pcbnew; print(pcbnew.GetBuildVersion())'
kicad-cli version
```

### 2. Start Proad

Download or clone this project, open a terminal in its directory, and run:

```sh
python3 proad.py serve
```

### 3. Open the workspace

Open **[http://127.0.0.1:8080](http://127.0.0.1:8080)** in your browser.

1. Select **Open workspace**, then **Load example** to fill in a supported brief.
2. Select **Run design** and follow the Design, Route, and Verify stages.
3. Inspect the board preview and check results. When a targeted repair succeeds, the workspace shows the before and after layouts.
4. Select **Download board package** to save the ZIP. You can also download the audit trail.

The default mode needs no model credentials or internet connection once KiCad is installed.

## For developers

### Run from the command line

Use a new output directory for each run:

```sh
python3 proad.py run --example right --output runs/right
python3 proad.py run --example left --output runs/left
```

To submit your own supported brief:

```sh
python3 proad.py run --brief "Design a two-layer, 3.3 V I2C temperature sensor board no larger than 29 x 24 mm. Put a four-pin connector on the left edge and add two mounting holes on the opposite diagonal." --output runs/custom
```

Proad uses `/usr/bin/python3` for KiCad's PCB bindings by default. For a different compatible installation, set:

| Environment variable | Purpose |
| --- | --- |
| `PROAD_CAD_PYTHON` | Python interpreter with KiCad's `pcbnew` bindings |
| `PROAD_KICAD_CLI` | Path to the `kicad-cli` executable |
| `PROAD_KICAD_LIBRARY` | KiCad library root; defaults to `/usr/share/kicad` |

### Optional local model

Install [Ollama](https://ollama.com/) and a model on the same machine. Keep its default listener on loopback, then run:

```sh
python3 proad.py --model YOUR_LOCAL_MODEL serve
```

The model has a narrow role: when KiCad reports a supported footprint conflict, it can choose from bounded resistor moves derived from the reported positions. Proad validates that choice and falls back to its built-in repair rule if the model is unavailable. Brief validation, routing, and acceptance checks are deterministic.

### How the design loop works

Proad generates the schematic and placements from its circuit description, then uses a two-layer grid search to route copper paths. KiCad performs electrical, layout, and schematic-to-board checks. Proad also measures the board geometry and compares exported schematic connectivity with the expected sensor circuit.

Each run allows up to four attempts, including one targeted repair. For supported layout findings, Proad moves the affected resistor away from the reported obstruction while keeping the connector and mounting holes in place. Other routing failures can trigger alternate placement profiles. Stop cancels the active process group.

### Tests and validation status

Run the automated tests in the configured Linux or WSL environment:

```sh
python3 -m unittest discover -s tests -v
```

The project's recorded validation includes:

- Real KiCad runs for two complete example briefs and 16 combinations of minimum and maximum dimensions, connector side, and mounting pattern.
- A right-edge example that repaired an overlapping component placement area and then passed with zero electrical violations, layout violations, unconnected items, or schematic parity issues.
- Automated coverage for exports, altered briefs, invalid inputs, incomplete reports, timeouts, cancellation, and the local HTTP workflow.
- JavaScript syntax checks and optional model selection exercised with a test double. A live model and visual browser execution still need verification.

This standalone build was created before the hackathon coding window. The official Trap Pack was unavailable, and fresh OS dependency installation time was not measured.

### Host a browser demo on Render

Deploy this directory as a **Render Docker Web Service** using the included `Dockerfile` and its default command. The existing demo configuration targets the Free compute plan.

1. Set the service root to this project directory.
2. Set the health check path to `/health`.
3. Open the HTTPS URL supplied by Render. The public demo has no sign-in. Run and download links use unlisted IDs, so use sample briefs you are comfortable sharing.

Render supplies the external URL and port. The demo allows one board generation at a time, at least 10 seconds between starts, and up to 40 runs per process. Save your board ZIP and audit trail before the instance sleeps or restarts. The demo uses the built-in repair logic and requires no model API key.

## License

Proad source is [MIT licensed](LICENSE). KiCad libraries are host dependencies, and the sample contains symbols and footprints embedded by the tools. See [KiCad library licensing](https://www.kicad.org/libraries/license/).
