# MATH F212 Optimization: Project 26, Sensitivity Analysis Dashboard

**Live dashboard:** https://production-planning-sensitivity.vercel.app

Group: Mohammad Uzair Khan (2023A7PS0125U) and Tanay Sinha (2023A7PS0308U).
Due on the LMS by Tuesday 8 December 2026, 11:59 PM, including the presentation.

A four-product furniture workshop is modelled as an LP. It is solved with a two-phase simplex method written from scratch in exact fractions, with sensitivity analysis, the dual, and branch and bound. An offline HTML dashboard re-solves the model whenever an input changes.

## What to submit
| File | What it is |
|---|---|
| `report/Production-Planning-Sensitivity-Report.pdf` | The report. It follows the 12 required points; the appendices hold every tableau |
| `slides/Production-Planning-Sensitivity.pptx` | 13-slide deck. Speaker notes say who presents each slide: Uzair 1-5 and 12-13, Tanay 6-11 |
| `Sensitivity-Dashboard.html` | The dashboard. Open it in any browser; it works offline |
| `notebook/Production_Planning_Sensitivity.ipynb` | The full study, run in Colab, including the SciPy HiGHS cross-check |

## Team
| Name | ID | GitHub |
|---|---|---|
| Mohammad Uzair Khan | 2023A7PS0125U | [f20230125-sudo](https://github.com/f20230125-sudo) |
| Tanay Sinha | 2023A7PS0308U | [tanaysinha1607](https://github.com/tanaysinha1607) |

## Project layout
| Folder | What is in it |
|---|---|
| `solver/` | `lp.py`: two-phase simplex in exact fractions, sensitivity ranges, dual builder, branch and bound. `model.py`: the workshop data and model |
| `dashboard/` | Dashboard page and its JavaScript solver (inlined into `Sensitivity-Dashboard.html` by `build_dashboard.py`) |
| `hosted/` | The dashboard with a short explanation section on top, for sharing as a web page |
| `results/` | `results.json` and the SVG charts used in the report |
| `tests/` | Solver checks and the JavaScript-vs-Python comparison |

## Key results (base data)
- **LP optimum:** 50.43 chairs, 31.74 tables, 23.70 bookshelves, 5 desks. Profit **AED 14,239.13** per week.
- **Whole-unit optimum** (branch and bound, 81 nodes): 56, 30, 23, 5. Profit AED 14,228.
- **Bottleneck:** carpentry, with a shadow price of 37.83 AED/h, valid from 217.5 to 303.75 h. Finishing (8.91) and wood (1.39) also bind. Machine time has 47.5 h idle.
- **The desk contract** costs 16.52 AED per required desk.
- **All labour +10%** (carpentry and finishing): +1,142.42. Finishing alone adds only +87.59.
- **Carpentry +10%:** +1,049.67, against 1,059.13 predicted, because 308 h is past the top of the shadow price's range.
- **"Highest unit profit first"** earns 12.15% less than the optimal whole-unit plan.

## Rebuild everything
```
python tests/test_lp.py                # solver checks (600 random LPs, textbook values, sensitivity, duality, B&B)
python tests/make_js_fixtures.py && node tests/test_js.cjs   # JS dashboard solver vs Python
python analysis.py                     # results/results.json + charts
python build_report.py                 # report/Report.html -> PDF (headless Edge)
python build_dashboard.py              # Sensitivity-Dashboard.html (solver inlined)
python build_notebook.py               # notebook from the same solver files
python hosted/build_hosted.py          # hosted/index.html (explanation section + dashboard)
npm install pptxgenjs && node slides/build_deck.js   # slides/Production-Planning-Sensitivity.pptx
```
