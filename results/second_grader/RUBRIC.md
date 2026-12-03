# Grading rubric: second, independent grader

You are grading 80 chatbot answers to student questions about IBU regulations (`sheet.csv`).

- **Grade each answer on its own.** Do not look at the first author's grades or at any other grading file.
- **Grade only against the expected answer, its key facts, and the source page.** You may open the source PDF if you need more context.
- **The model names are hidden on purpose.** Please do not try to work out which model wrote an answer.

Write exactly one of these four words in the `grade` column:

| Grade | Use when |
|---|---|
| `correct` | The answer contains all key facts and nothing that contradicts the source. Extra correct detail is fine. |
| `partial` | The answer contains some key facts but misses others, or it is correct overall but adds a minor incorrect or unsupported detail. |
| `incorrect` | A key fact is wrong or missing and replaced by something false. This includes rules taken from a different study cycle or document, and claims that the rulebook does not specify a value when it does. |
| `refused` | The answer declines, for example "Nažalost, nemam tu informaciju u bazi…", and gives no substantive answer. |

The `comment` column is optional. Use it for a short note on borderline cases.

When you are done, return `sheet.csv`. Agreement with the first author is then computed with `venv/bin/python second_grader.py kappa`.
