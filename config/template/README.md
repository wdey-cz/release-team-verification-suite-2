# RTVS2 HTML report - file layout

The HTML report is rendered by `ReportGenerator.generate_html()` in
`config/report_generator.py` and styled to match the controller app theme
(light and dark palettes from `controller_gui.THEMES`).

    template/
    ├── report_template_combinedco.html  # Jinja template (autoescaped)
    ├── css/
    │   ├── dashboard.css    # theme variables, layout, overview, cards, animations
    │   ├── sidebar.css      # sidebar, nav, theme toggle, account box
    │   ├── sections.css     # lane / test / case accordions, logs, toolbar
    │   ├── graphs.css       # chart cards
    │   ├── profile.css      # operator profile page
    │   └── snake.css        # snake page
    ├── js/
    │   ├── vendor/chart.umd.min.js  # Chart.js 4 (MIT), bundled so the report works offline
    │   ├── utils.js         # window.RTVS helpers (theme colours, toast, copy, export)
    │   ├── navigation.js    # page switching, hash routing, sidebar, theme toggle
    │   ├── graphs.js        # lazily rendered charts, re-render on theme change
    │   ├── sections.js      # filters, search, expand/collapse, prev/next, openTarget
    │   ├── profile.js       # profile stats popup, confetti
    │   ├── snake.js         # snake game
    │   └── app.js           # entry point
    └── assets/              # copied next to the generated report

## generate_html parameters

    generate_html(run_id, output_dir, icon_path=None, theme="light",
                  operator=None, font_path=None)

- `icon_path`: logo copied into the output folder (missing file only logs a warning).
- `theme`: initial theme, `light` or `dark`.
- `operator`: fallback operator name when the run has no user names stored.
- `font_path`: defaults to `assets/fonts/Inter.ttf`.

## How the data reaches the JS

The template renders a single bootstrap line:

    window.REPORT = {{ report_data | tojson }};

`report_data` contains `runId`, `theme`, `operator`, `totals`, `testTotals`,
`lanes`, `tests` and `trend` (last 10 runs of the same package). The JS and CSS
files contain no Jinja and are fully static.

## Script load order

vendor/chart.umd.min.js → utils → navigation → graphs → sections → profile → snake → app

## Browser storage keys

- `rtvsReportTheme`: last chosen theme
- `rtvsReportSidebar`: sidebar collapsed state
- `rtvsSnakeBest`: snake best score

## Notes

All links are relative (`css/...`, `js/...`, `assets/...`), so the output folder
can be opened directly from disk or zipped and shared.