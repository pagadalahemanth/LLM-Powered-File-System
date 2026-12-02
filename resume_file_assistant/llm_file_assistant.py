"""A small command-line assistant that uses an LLM to call local file tools."""

import json
import os
from typing import Any, Type

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from fs_tools import list_files, read_file, search_in_file, write_file

load_dotenv()

MODEL_NAME = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
MAX_TOOL_ROUNDS = 6


# Pydantic input models validate the JSON arguments returned by the LLM.
class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadFileInput(ToolInput):
    filepath: str = Field(description="Path to a PDF, TXT, or DOCX file inside the workspace.", min_length=1)


class ListFilesInput(ToolInput):
    directory: str = Field(description="Directory inside the workspace. Example: resumes.", min_length=1)
    extension: str | None = Field(default=None, description="Optional extension filter, such as .pdf or .txt.")


class WriteFileInput(ToolInput):
    filepath: str = Field(description="Output file path inside the workspace. Example: output/resume_summary.txt.", min_length=1)
    content: str = Field(description="Text content to write to the file.")


class SearchInFileInput(ToolInput):
    filepath: str = Field(description="Path to a PDF, TXT, or DOCX file inside the workspace.", min_length=1)
    keyword: str = Field(description="Keyword or phrase to search for. Matching is case-insensitive.", min_length=1)


def make_tool_definition(name: str, description: str, input_model: Type[BaseModel]) -> dict[str, Any]:
    """Convert a Pydantic input model into an LLM function-tool definition."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": input_model.model_json_schema(),
        },
    }


TOOL_REGISTRY: dict[str, tuple[Type[BaseModel], Any]] = {
    "read_file": (ReadFileInput, read_file),
    "list_files": (ListFilesInput, list_files),
    "write_file": (WriteFileInput, write_file),
    "search_in_file": (SearchInFileInput, search_in_file),
}

TOOLS = [
    make_tool_definition(
        "read_file",
        "Read a PDF, TXT, or DOCX resume and return its text content and metadata.",
        ReadFileInput,
    ),
    make_tool_definition(
        "list_files",
        "List files in a workspace directory. Optionally filter by extension such as .pdf.",
        ListFilesInput,
    ),
    make_tool_definition(
        "write_file",
        "Write text to a file inside the workspace. Create parent directories when needed.",
        WriteFileInput,
    ),
    make_tool_definition(
        "search_in_file",
        "Search a PDF, TXT, or DOCX file for a case-insensitive keyword and return surrounding context.",
        SearchInFileInput,
    ),
]

SYSTEM_PROMPT = """You are a helpful resume file assistant.

You can use only the file tools provided to you. File paths are relative to the workspace.
The default workspace contains a 'resumes' folder and an 'output' folder.

Rules:
1. Use list_files before trying to read or search multiple resumes.
2. Use read_file to inspect a resume. Do not claim you read a file unless the tool succeeds.
3. Use search_in_file to find a keyword in a specific resume. For a folder-wide search, list the files first and search each supported resume file.
4. To create a summary, read the requested resume first, write a concise summary using only facts found in that resume, and save it under output/.
5. Never invent skills, employers, dates, education, or achievements that are not present in the resume.
6. If a tool reports an error, explain it clearly instead of pretending the operation worked.
7. Keep the final answer clear and mention which files were read, searched, or created.
"""


def execute_tool(tool_name: str, arguments_json: str) -> Any:
    """Validate and execute one tool requested by the LLM."""
    if tool_name not in TOOL_REGISTRY:
        return {"success": False, "error": f"Tool is not available: {tool_name}"}

    input_model, function = TOOL_REGISTRY[tool_name]

    try:
        arguments = json.loads(arguments_json or "{}")
        validated_arguments = input_model.model_validate(arguments)
        return function(**validated_arguments.model_dump())
    except json.JSONDecodeError as exc:
        return {"success": False, "error": f"Tool arguments were not valid JSON: {exc}"}
    except ValidationError as exc:
        return {"success": False, "error": "Tool argument validation failed", "details": exc.errors()}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def create_client() -> Any:
    """Create an OpenAI-compatible client configured for OpenRouter."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "your_openrouter_api_key_here":
        raise RuntimeError(
            "OPENROUTER_API_KEY is missing or still has the example placeholder. "
            "Add a valid OpenRouter API key to the .env file before running the assistant."
        )

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The OpenAI SDK is missing. Run: pip install -r requirements.txt") from exc

    return OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
    )


def run_assistant(client: Any, user_question: str) -> str:
    """Run the manual LLM tool-calling loop and return the final answer."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_question},
    ]

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0,
        )

        assistant_message = response.choices[0].message
        tool_calls = assistant_message.tool_calls

        if not tool_calls:
            return assistant_message.content or "The assistant did not return a text response."

        # Keep the assistant's tool-call message in the conversation history.
        messages.append(assistant_message.model_dump(exclude_none=True))

        # Run every tool requested in this response and send each result back.
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            tool_arguments = tool_call.function.arguments
            print(f"\n[Tool call] {tool_name}({tool_arguments})")

            tool_result = execute_tool(tool_name, tool_arguments)
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(tool_result, ensure_ascii=False, default=str),
            })

    # Ask for a final response after the safety limit on tool-calling rounds.
    final_response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages + [{
            "role": "system",
            "content": "Do not call more tools. Summarize the results already provided.",
        }],
        temperature=0,
    )
    return final_response.choices[0].message.content or "The assistant could not summarize the tool results."


def main() -> None:
    """Start a small interactive command-line chat."""
    try:
        client = create_client()
    except Exception as exc:
        print(f"Setup error: {exc}")
        return

    print("Resume File Assistant")
    print("Type a request, or type 'exit' to quit.")
    print("Example: Read all resumes in the resumes folder.\n")

    while True:
        try:
            user_question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_question.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if not user_question:
            continue

        try:
            answer = run_assistant(client, user_question)
            print(f"\nAssistant: {answer}\n")
        except Exception as exc:
            print(f"\nAssistant error: {exc}\n")


if __name__ == "__main__":
    main()
