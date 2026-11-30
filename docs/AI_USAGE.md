# Generative AI usage

Used to help debug, improve upon error handling, data dictionary formatting, code formatting, and ensured clear, concise wording throughout the project. 

Used to build the dashboard

Used to build a data sources page to ensure team was aligned

Used to build the README and requirements


## How the AI-generated code was tested

Checked on Nov 30, 2026:

- **Notebooks:** `get_data`, `exploratory_analysis` and `modeling` were re-run top to bottom on a clean copy of the repo. All 80 code cells ran with no errors. The rebuilt `chokepoints_weekly`, `chokepoints_long`, `chokepoints_monthly` and `chokepoint_info` tables match the saved files, and the rebuilt `results/experiments_07.csv` matches the saved log to within 0.01 on every number.
- **Dashboard:** `app/streamlit_app.py` was run with Streamlit's `AppTest`. It loads with no errors, shows all 26 strait sliders, and redraws with no errors after a slider is moved.
- **Numbers:** the results quoted in the README were compared with `results/experiments_07.csv`.
