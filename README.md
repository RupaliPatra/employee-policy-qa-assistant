# Employee Policy Q&A Assistant

A small terminal app that searches fictional employee policies stored in PostgreSQL, then asks the OpenAI API to answer using the retrieved sections. Every non-fallback answer displays its supporting policy title and heading.

## Requirements

- Windows PowerShell
- Python 3.10 or later
- PostgreSQL 14 or later running locally
- An OpenAI API key for live answers

## Setup on Windows PowerShell

1. Install PostgreSQL for Windows. During installation, set a password for the `postgres` user. The example below assumes PostgreSQL 16 is installed in its standard folder; change `16` to your installed version if needed.

2. Create the project database. `psql` will prompt for the `postgres` password:

   ```powershell
   $pgBin = "C:\Program Files\PostgreSQL\16\bin"
   & "$pgBin\psql.exe" -U postgres -h localhost -p 5432 -c "CREATE DATABASE employee_policies;"
   ```

3. In PowerShell, move to this project folder, create a virtual environment, and install packages:

   ```powershell
   Set-Location "A:\employee-policy-qa-assistant"
   py -m venv .venv
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

4. Create your local settings file and edit it. Replace the database password and OpenAI placeholder values:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   `DATABASE_URL` connects the app to your local PostgreSQL database. `OPENAI_API_KEY` and `OPENAI_MODEL` configure the LLM provider. Keep `.env` private; it is not tracked as a project file.

5. Load the policy sections, start the app, and run offline checks:

   ```powershell
   python load_policies.py
   python app.py
   python -m unittest discover -s tests -v
   ```

   The loader can be run again safely: section IDs are derived from policy filenames and headings, and PostgreSQL upserts existing IDs.

6. Run SQL retrieval evaluation. This does not call the LLM:

   ```powershell
   python evaluate.py
   ```

   To also evaluate live answers (this calls the configured API for all 20 questions and may incur API charges):

   ```powershell
   python evaluate.py --with-api
   ```

   Results are written to `evaluation_results\retrieval_evaluation.json`. SQL retrieval hits are measured separately from answer accuracy, citation correctness, and fallback behavior. Without `--with-api`, answer metrics are marked as not run; the mocked automated checks do not require an API key.

## How retrieval works

The loader stores each Markdown `##` section as one PostgreSQL row. PostgreSQL builds a generated `tsvector` from the policy title, heading, and section text, and a GIN index speeds up searches.

For each question, the retrieval module passes the question twice as a parameter to `plainto_tsquery('english', %s)`: once to match the stored search vector with `@@`, and once to calculate `ts_rank_cd` relevance. `plainto_tsquery` turns natural-language words into a safe query without requiring users to write PostgreSQL search syntax. Results are ordered by relevance, with section ID as a stable tie-breaker, and the parameterized `LIMIT` returns no more than three sections. PostgreSQL handles the complete retrieval process; there is no vector database or external search service.

The answer module sends only those retrieved sections and the question to the model. It accepts a response only if it includes at least one citation ID from those sections; Python resolves valid IDs to the terminal citations. No matches skip the API call. Missing evidence or invalid citations use the fixed fallback.

## Sample terminal interactions

```text
Employee Policy Q&A Assistant (type 'exit' to quit)

Your question: Who should I contact if I'm sick?

If you're sick and unable to work, contact your manager as soon as possible, preferably before your normal start time.
Source: Attendance Policy → Reporting an Absence

Your question: Does the company reimburse gym memberships?

I couldn’t find that information in the available policies.

Your question: exit
```

The exact wording of a live model answer can vary. The policy citation and fallback format are produced by the application.

## Evaluation notes

The 20 questions in `evaluation_questions.json` include direct questions, paraphrases, and six questions outside the policies. For answerable questions, each entry records the expected section ID and key facts; unanswerable questions expect the fixed fallback.

`python evaluate.py` reports how many answerable questions had their expected section in PostgreSQL's top three. This retrieval metric is independent of answer quality. `python evaluate.py --with-api` additionally reports:

- **Answer accuracy:** all listed key-fact phrases appear in the generated answer (a simple, reproducible phrase check).
- **Citation correctness:** the expected section ID appears among the cited IDs.
- **Fallback behavior:** each unanswerable question receives the exact fallback.

The automated tests use mocked responses for no-match behavior, invalid citations, valid citations, stable section IDs, and repeat loading. A live answer evaluation is reported only when `--with-api` is actually run.

## Project files

- `policies\` — five fictional policy documents.
- `policy_assistant\loader.py` — heading-based Markdown parsing and PostgreSQL upserts.
- `policy_assistant\retrieval.py` — parameterized PostgreSQL full-text search.
- `policy_assistant\answer.py` — LLM request and citation validation.
- `policy_assistant\cli.py` — interactive terminal loop and readable errors.
- `evaluation_questions.json` — exactly 20 evaluation cases.
- `evaluate.py` — retrieval evaluation and optional live answer evaluation.
- `tests\test_workflow.py` — offline automated workflow checks.
