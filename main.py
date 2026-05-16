from llm_evaluator import app


for rows in google_sheet.get({}):
    app.ainvoke(rows)
