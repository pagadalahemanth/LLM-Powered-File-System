# Resume File Assistant

A beginner-friendly Python project that demonstrates LLM tool calling with local file operations. It reads resume files, lists files, searches for keywords, and writes summary files.

## What the project demonstrates

- `read_file(filepath)`: extract text and metadata from PDF, TXT, and DOCX files.
- `list_files(directory, extension=None)`: list files and optionally filter by extension.
- `write_file(filepath, content)`: write UTF-8 text and create missing folders.
- `search_in_file(filepath, keyword)`: case-insensitive keyword search with surrounding context.
- LLM tool calling: the model requests a named tool with JSON arguments; Python validates and executes it; the result is sent back to the model for its final answer.

The project uses a direct Python implementation of the tool-calling loop. It does not use LangChain, MCP, RAG, a database, or a web interface.

## Project structure

```text
resume_file_assistant/
├── fs_tools.py
├── llm_file_assistant.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── COPILOT_GUIDE.md
└── workspace/
    ├── resumes/
    │   ├── alex_morgan.txt
    │   ├── riya_sharma.pdf
    │   ├── daniel_kim.docx
    │   ├── meera_nair.pdf
    │   ├── rohan_verma.docx
    │   └── sara_johnson.txt
    └── output/
```

## Requirements

- Python 3.10 or newer
- An OpenRouter API key
- A model available in your OpenRouter account that supports tool calling

The project uses the OpenAI Python SDK with OpenRouter's OpenAI-compatible Chat Completions endpoint. The endpoint, API key, and model name are configurable in `.env`.

## Installation (Windows PowerShell)

1. Open the project folder in VS Code.
2. Open Terminal → New Terminal.
3. Create a virtual environment:

   ```powershell
   py -m venv .venv
   ```

4. Activate it:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell reports that script execution is disabled, allow scripts only
   for this terminal process, then activate again:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

   This does not change the machine-wide execution policy. If your organization
   blocks even the process-scoped setting, skip activation and run the virtual
   environment's Python directly, for example:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe llm_file_assistant.py
   ```

5. Upgrade pip:

   ```powershell
   python -m pip install --upgrade pip
   ```

6. Install the dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

7. Create your local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

8. Open `.env` and replace `your_openrouter_api_key_here` with your own OpenRouter key. Do not share this key or commit `.env` to GitHub.
9. Confirm that `OPENROUTER_MODEL` is a model enabled for your account and supports tool calling. The example default is `openai/gpt-4o-mini`; model access can vary.
10. Keep the dummy resumes inside `workspace/resumes/`. You can add your own PDF, TXT, or DOCX files there.

If the app reports that `OPENROUTER_API_KEY` is missing or still has the
example placeholder, edit `.env` and replace the placeholder with a valid key
from OpenRouter. If you receive an HTTP 401 response, check the key and model
configuration; never paste the key into a terminal command, chat, or submission.

## Installation (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Then add your OpenRouter key and check the model name in `.env`.

## Run the assistant

From the project root, with the virtual environment activated:

```bash
python llm_file_assistant.py
```

Try these requests:

```text
Read all resumes in the resumes folder.
Find resumes mentioning Python experience.
Find all PDF resumes in the resumes folder.
Create a summary file for resume riya_sharma.pdf.
Search daniel_kim.docx for React experience.
```

The assistant prints tool calls as they happen. For example, a folder-wide search should first list the files and then call `search_in_file` for the relevant resumes. A summary request should read the resume and then call `write_file` to save a text summary under `workspace/output/`.

## Test the file tools without using the LLM

Activate the virtual environment, then run:

```bash
python -c "from fs_tools import list_files, read_file, search_in_file; print(list_files('resumes')); print(read_file('resumes/alex_morgan.txt')['metadata']); print(search_in_file('resumes/alex_morgan.txt', 'PYTHON'))"
```

This checks file operations without making an API request.

For the remaining guide checks, run:

```powershell
python -c "from fs_tools import list_files, read_file, search_in_file, write_file; print('PDFs:', list_files('resumes', '.pdf')); print('Write:', write_file('output/demo/summary.txt', 'Test content')); print('Outside workspace:', read_file('../../some_file.txt'))"
```

Confirm that the PDF list contains only PDFs, the nested output write succeeds,
and the outside-workspace read returns an error. You can then remove
`workspace/output/demo/summary.txt` and its empty `demo` folder.

## File access and safety

- The default allowed folder is `workspace/`.
- Tool paths are relative to `workspace/`. For example, use `resumes/riya_sharma.pdf` or `output/summary.txt`.
- Paths outside the workspace are rejected. This prevents an LLM-generated tool request from reading or overwriting arbitrary files elsewhere on the computer.
- `list_files` lists files directly inside a folder; it is not recursive.
- PDF text extraction works for PDFs that contain selectable text. Scanned/image-only PDFs need OCR, which is intentionally not included in this basic project.
- `write_file` writes text. Use `.txt` or `.md` for generated summaries.

## Demo video (2-3 minutes)

Suggested flow:

1. **0:00-0:20** - Show the project folders and the six dummy resumes. Point out that the samples include PDF, TXT, and DOCX.
2. **0:20-0:45** - Start `python llm_file_assistant.py` and ask: `Read all resumes in the resumes folder.` Show `list_files` and `read_file` tool calls in the terminal.
3. **0:45-1:25** - Ask: `Find resumes mentioning Python experience.` Show the assistant listing resumes and calling `search_in_file`.
4. **1:25-2:10** - Ask: `Create a summary file for resume_riya_sharma.pdf` (or `riya_sharma.pdf`). Show `read_file` followed by `write_file`.
5. **2:10-2:40** - Open the generated file in `workspace/output/` and explain the tool-calling loop: model request → Python validation and execution → tool result → final LLM response.

Use a model that supports tool calling, and verify your API key before recording.

## Completion and submission checklist

Before submitting the project:

1. Confirm the six fictional sample resumes are present in
   `workspace/resumes/` and include TXT, PDF, and DOCX formats.
2. Complete the no-API file-tool checks above, including the extension filter,
   nested write, case-insensitive search, and rejected outside-workspace path.
3. Configure `.env` locally and run `python llm_file_assistant.py`. Do not
   include `.env`, your API key, or `.venv/` in submitted files.
4. Demonstrate at least two tools in the running app. For the full demo, show
   listing/reading resumes, searching for Python, and creating a summary under
   `workspace/output/`.
5. Record a 2-3 minute demo video using the outline above. Explain the flow in
   your own words: model request → Pydantic validation → Python tool execution
   → tool result sent back → model response.
6. Review `fs_tools.py`, `llm_file_assistant.py`, `requirements.txt`, and
   `README.md` so you can explain each function and dependency during
   evaluation.
7. Submit the source project and demo video using the course's required
   platform, naming convention, and file format. Check the course portal or
   instructor's instructions for those administrative details; they are not
   specified in this project guide.

## Limitations kept intentionally simple

- No OCR for scanned PDFs.
- No recursive directory listing.
- No persistent chat history between separate user requests.
- No database, GUI, RAG, LangChain, or MCP.
- The LLM may occasionally choose the wrong tool or arguments; Pydantic validation and clear tool errors help the app handle this safely.
