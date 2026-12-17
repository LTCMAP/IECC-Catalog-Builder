# FileMaker program export (program outlines)

Program pages can come from FileMaker instead of `content/programs/*.json`. Until the export exists, the JSON files are used and nothing changes.

## What the export should look like

One FileMaker XML export (FMPXMLRESULT, same kind as the course export) with **one row per course row (PRGC)**, ordered however is convenient. Each row carries its semester's (PRGS) and program's (PRGM) fields through the relationships:

| Builder needs | FileMaker field (default) | Notes |
|---|---|---|
| program code | `PRGM::PRGM_CODE` | e.g. `NUR D350`, or `D350` with `PRGM_PREFIX` |
| program title, type | `PRGM::PRGM_TITLE`, `PRGM::PRGM_TYPE` | type is Transfer, Degree or Certificate |
| overview, total | `PRGM::PRGM_OVERVIEW`, `PRGM::PRGM_TOTAL` | total is checked against the courses |
| Gen Ed hours | `PRGM::PRGM_GE_HOURS` | prints in footnote 1, checked against rows marked 1 |
| program footnotes | `PRGM::PRGM_FOOTNOTES` | one per line, starting with the number: `4 Must earn a C or better…` |
| campuses | `PRGM::PRGM_CAMPUSES` (or one yes/no field per college) | |
| semester name, order | `PRGS::PRGS_NAME`, `PRGS::PRGS_ORDER` | |
| Semester Gen Ed OverRide | `PRGS::PRGS_GE_HOURS_OR` | blank = add up the rows |
| row order, course, label | `PRGC_ORDER`, `PRGC_SUBNUM`, `PRGC_LABEL` | label for elective slots with no course |
| row credits | `PRGC_CREDITS` | needed for variable-credit courses and slots |
| OR | `PRGC_OR` | marks a row that is an alternative to the row above it |
| notes | `PRGC_NOTES_ALL` | e.g. `1,2` — automatic plus manual |

If FileMaker's names differ, change the right-hand side in `config/program-export-fields.json`; no code changes needed. A missing required field stops with an error in the report that names it.

Course titles and credits still come from the course (CRSM) export, so they're never typed twice.

## How notes print

- Each course row gets its notes as a superscript after the title (`1,2`).
- Footnotes print only for numbers the program uses: 1 = `General Education Hours (N)`, 2 and 3 = the shared wording (FileMaker GLOB_NOTE_2/3; override in `catalog.json` under `"note_text"`), 4+ = the program's own footnotes.
- `V` prints before the credit hours of variable-credit courses, and "V = variable credit" is added when a program has one.
- New report warnings: *Program Gen Ed hours differ* and *Program note without footnote text*.

## Running it

```
catalog-builder --export C:\Catalog\FM\crsm.xml --program-export C:\Catalog\FM\programs.xml
```

or `"program_export"` in `config.json`. A program in the export replaces the JSON file with the same code; JSON-only programs stay. `option_groups` from a JSON file carry over until FileMaker has them.

`tests/sample-program-export.xml` is a made-up example of the layout.

## Three-file export (PRGM.mer, PRGS.mer, PRGC.mer)

The builder also reads FileMaker's three "Merge" exports directly. Put `PRGM.mer`, `PRGS.mer` and `PRGC.mer`
in one folder and point `--program-export` (or `"program_export"` in `config.json`) at the folder.
Keep these files out of Git, like the course export.

- Programs with `PRGM_STATUS` other than `Y` are left out.
- Semesters join on `PRGS_PRGM_ID` = `PRGM_ID`; course rows join on `PRGC_PRGS_ID` = `PRGS_ID`.
- `PRGC_OR` = `YES` marks a row that is an alternative to the row **after** it.
- A course row with no hours is one choice in a pick-list: it prints without hours and isn't added up.
- `NOTE:` rows print as notes inside the semester; rows like `LIFE SCIENCES:` print as sub-headings.
- Semester hours come from `PRGS_CREDIT_HOURS` (0 = a list to choose from), the total from `PRGS_CREDIT_HOURS_TOTAL`.
- Gen Ed hours and footnotes 2+ are read from `PRGM_FOOTNOTES`.
- `PRGM_DESC` keeps its paragraphs and bold text.
