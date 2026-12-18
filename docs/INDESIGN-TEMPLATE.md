# Filling Marketing's InDesign template

Marketing designs the catalog in InDesign. The builder fills their file with this build's content, so the design
stays theirs and the content stays FileMaker's.

## Set up

1. In InDesign, save the catalog as **IDML** (File > Save As > InDesign Markup) next to the builder, e.g.
   `C:\Catalog\template\IECC-Academic-Catalog-2027-28-Restructured-v2.idml`.
2. Point the builder at it: `"indesign_template": "C:\\Catalog\\template\\....idml"` in `config.json`,
   or `--indesign-template <path>`.
3. Each build writes `indesign\IECC-Academic-Catalog-<year>-template.idml` beside the usual IDML.
   Open it in InDesign and save it as `.indd`.

Keep the template's **Document fonts** folder beside the filled file when you open it.

## What gets filled

| Template part | Found by | Filled from |
|---|---|---|
| Course Information | the story whose Section Title is "Course Information" | course export (CRSM): every course, same styles as before |
| Program pages (master C) | the body story's Degree Detail line, which starts with the program code (`WELD C276`) | program export (PRGM/PRGS/PRGC) + course export |

On a program page the builder rewrites the body story: description, degree line with campus letters, one
requirement table per semester (hours, heading, code, title with note numbers, credits), total and footnotes.
The page's title story is left alone, so a title Marketing shortened stays as they set it. Long lists of choices
(six or more courses shown without hours) become one row per subject, `LSC | 1101, 1102, 1104`, as Marketing lays
out the transfer degrees.

Program descriptions come from FileMaker (`PRGM_DESC`). To keep the template's own wording instead, set
`"indesign_keep_template_descriptions": true`. A program with no description in FileMaker keeps the template's text.

Everything else in the template is left exactly as it is: pages, masters, frames, styles, the location pages,
pathway pages, policies and so on.

## The report

- *Template program page not in FileMaker*: a page whose code isn't in the program export. Its text is untouched.
- *Program has no page in the InDesign template*: a program in the export with nowhere to go. Marketing adds a
  page (duplicate any program page and type the code into its Degree Detail line).

A page can overflow when FileMaker's outline is longer than Marketing's design allowed for. InDesign shows it as
overset text: make the frame bigger or add a page.
