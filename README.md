# ReCell AI

**ReCell AI** is a second-life EV battery screening and repurposing simulation
by **Team ReGenX**.

GitHub: [ReCell_AI](https://github.com/deeshjaga704-glitch/ReCell_AI)

## Project Overview

ReCell AI demonstrates an educational workflow for assessing used EV battery
modules, matching eligible modules to potential second-life applications, and
assembling compatible virtual packs. The project includes a desktop interface,
a command-line pipeline, SQLite persistence, and sustainability reporting.

## Key Features

- **UL 1974-inspired multi-factor screening** to assess battery health and
  support safety-first disposition decisions.
- **Application Matching & Greedy Virtual Pack Optimization** to match
  eligible modules with second-life uses and assemble compatible packs.
- **33-FPS Animated Tkinter Factory Simulation** visualizing the virtual
  screening and repurposing workflow.
- **SQLite Persistence** for retaining screening and application data in the
  included `recell.db` database.
- **Dark-Mode Matplotlib Sustainability Reports** for visualizing reuse and
  sustainability outcomes.

## Project Folder Structure

```text
ReCellAI/
├── app.py                  # Desktop GUI entry point
├── main.py                 # Command-line pipeline entry point
├── database.py             # SQLite schema and persistence helpers
├── recell.db               # Pre-seeded SQLite database
├── requirements.txt        # Python dependencies
├── LICENSE.md
├── README.md
├── .gitignore
├── core/                   # Screening, classification, matching, optimization
├── data/
│   └── sample_batch.csv    # Sample battery intake data
├── reports/                # Example and generated reports
├── simulation/             # Animated Tkinter factory simulation
└── ui/                     # Desktop dashboard, intake, packs, and reports views
```

The pre-seeded database, sample CSV data, and reports are kept in the repository
so they are available immediately after cloning.

## Setup & Run Instructions

From the project directory, install the dependencies:

```bash
pip install -r requirements.txt
```

Launch either the desktop application or the command-line pipeline:

```bash
python app.py
```

```bash
python main.py
```

## Educational Disclaimer

ReCell AI is an educational decision-support tool and virtual battery
repurposing simulation inspired by UL 1974 screening principles. It does not
constitute certified battery safety testing or regulatory certification.
