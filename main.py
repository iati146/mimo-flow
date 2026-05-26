#!/usr/bin/env python3
"""
MiMo Flow - AI-powered workflow automator powered by Xiaomi MiMo AI.
Define workflows in YAML, AI decides tool usage, executes step by step.
"""

import os
import sys
import json
import subprocess
import shutil
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime

import yaml
from openai import OpenAI
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich import box

load_dotenv()

console = Console()

# ── Configuration ──────────────────────────────────────────────────────────────
MIMO_API_KEY = os.getenv("MIMO_API_KEY", "")
MIMO_BASE_URL = os.getenv("MIMO_BASE_URL", "https://api.xiaomimo.com/v1")
MIMO_MODEL = os.getenv("MIMO_MODEL", "mimopro/mimo-v2.5")

client = OpenAI(api_key=MIMO_API_KEY, base_url=MIMO_BASE_URL)

# ── Tool Definitions ───────────────────────────────────────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to read"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file (creates or overwrites)",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path to write"},
                    "content": {"type": "string", "description": "Content to write"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List files in a directory",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path"},
                    "pattern": {"type": "string", "description": "Glob pattern (e.g. '*.py')", "default": "*"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Execute a shell command and return output",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute"},
                    "timeout": {"type": "integer", "description": "Timeout in seconds", "default": 30},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "http_request",
            "description": "Make an HTTP GET/POST request",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to request"},
                    "method": {"type": "string", "enum": ["GET", "POST"], "default": "GET"},
                    "data": {"type": "string", "description": "POST data (JSON string)"},
                    "headers": {"type": "object", "description": "HTTP headers"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "copy_file",
            "description": "Copy a file from source to destination",
            "parameters": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Source path"},
                    "destination": {"type": "string", "description": "Destination path"},
                },
                "required": ["source", "destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "move_file",
            "description": "Move/rename a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Source path"},
                    "destination": {"type": "string", "description": "Destination path"},
                },
                "required": ["source", "destination"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for text patterns in files (grep-like)",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Search pattern (regex)"},
                    "path": {"type": "string", "description": "Directory to search in"},
                    "file_glob": {"type": "string", "description": "File pattern (e.g. '*.py')"},
                },
                "required": ["pattern", "path"],
            },
        },
    },
]


# ── Tool Execution ─────────────────────────────────────────────────────────────
def execute_tool(name: str, args: dict) -> str:
    try:
        if name == "read_file":
            p = Path(args["path"]).expanduser()
            if not p.exists():
                return json.dumps({"error": f"File not found: {args['path']}"})
            content = p.read_text(encoding="utf-8", errors="replace")
            if len(content) > 50000:
                content = content[:50000] + "\n... (truncated)"
            return json.dumps({"content": content})

        elif name == "write_file":
            p = Path(args["path"]).expanduser()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"], encoding="utf-8")
            return json.dumps({"success": True, "bytes_written": len(args["content"])})

        elif name == "list_directory":
            p = Path(args["path"]).expanduser()
            pattern = args.get("pattern", "*")
            if not p.is_dir():
                return json.dumps({"error": f"Not a directory: {args['path']}"})
            files = sorted(str(f.relative_to(p)) for f in p.glob(pattern))
            return json.dumps({"files": files, "count": len(files)})

        elif name == "run_shell":
            timeout = args.get("timeout", 30)
            result = subprocess.run(
                args["command"],
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=os.getcwd(),
            )
            return json.dumps({
                "stdout": result.stdout[:5000],
                "stderr": result.stderr[:2000],
                "returncode": result.returncode,
            })

        elif name == "http_request":
            url = args["url"]
            method = args.get("method", "GET")
            headers = args.get("headers", {})
            data = args.get("data", None)
            if data and isinstance(data, str):
                data = data.encode("utf-8")
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = resp.read().decode("utf-8", errors="replace")[:10000]
                return json.dumps({"status": resp.status, "body": body})

        elif name == "copy_file":
            src, dst = Path(args["source"]).expanduser(), Path(args["destination"]).expanduser()
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(str(src), str(dst), dirs_exist_ok=True)
            else:
                shutil.copy2(str(src), str(dst))
            return json.dumps({"success": True})

        elif name == "move_file":
            src, dst = Path(args["source"]).expanduser(), Path(args["destination"]).expanduser()
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            return json.dumps({"success": True})

        elif name == "search_files":
            pattern = args["pattern"]
            path = args["path"]
            file_glob = args.get("file_glob", "*")
            cmd = f"grep -rn '{pattern}' --include='{file_glob}' '{path}' 2>/dev/null | head -50"
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
            return json.dumps({"matches": result.stdout[:5000], "count": len(result.stdout.strip().split('\n')) if result.stdout.strip() else 0})

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        return json.dumps({"error": str(e)})


# ── Agent Loop ─────────────────────────────────────────────────────────────────
class WorkflowAgent:
    def __init__(self, workflow: dict):
        self.workflow = workflow
        self.steps = workflow.get("steps", [])
        self.context = workflow.get("context", {})
        self.results = []
        self.max_iterations = 20

    def run(self):
        console.print(Panel(
            f"[bold cyan]{self.workflow.get('name', 'Unnamed Workflow')}[/bold cyan]\n"
            f"{self.workflow.get('description', 'No description')}",
            title="🚀 MiMo Flow",
            box=box.DOUBLE,
        ))

        for i, step in enumerate(self.steps, 1):
            self._run_step(i, step)

        console.print(Panel(
            "\n".join(f"✅ Step {r['step']}: {r['status']}" for r in self.results),
            title="📊 Workflow Complete",
            box=box.ROUNDED,
        ))

    def _run_step(self, step_num: int, step: dict):
        task = step.get("task", "")
        name = step.get("name", f"Step {step_num}")

        console.print(f"\n[bold yellow]━━━ Step {step_num}: {name} ━━━[/bold yellow]")
        console.print(f"[dim]Task: {task}[/dim]")

        # Build context from previous steps
        prev_context = ""
        if self.results:
            prev_context = "\n\nPrevious step results:\n" + "\n".join(
                f"Step {r['step']} ({r['name']}): {r['summary']}" for r in self.results
            )

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a workflow automation agent. Execute tasks using the available tools. "
                    "Be precise and efficient. Use the minimum tools needed. "
                    f"Workflow context: {json.dumps(self.context)}\n"
                    f"{prev_context}"
                ),
            },
            {"role": "user", "content": task},
        ]

        iterations = 0
        while iterations < self.max_iterations:
            iterations += 1
            response = client.chat.completions.create(
                model=MIMO_MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.2,
            )

            msg = response.choices[0].message
            messages.append(msg)

            if msg.tool_calls:
                for tc in msg.tool_calls:
                    fn_name = tc.function.name
                    try:
                        fn_args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        fn_args = {}

                    console.print(f"  🔧 [cyan]{fn_name}[/cyan]({json.dumps(fn_args)[:100]})")
                    result = execute_tool(fn_name, fn_args)
                    result_preview = result[:200]
                    console.print(f"  → [dim]{result_preview}[/dim]")

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    })
            else:
                # Final response for this step
                summary = msg.content or "Completed"
                console.print(f"  [green]✓ {summary[:200]}[/green]")
                self.results.append({
                    "step": step_num,
                    "name": name,
                    "status": "✅ Done",
                    "summary": summary[:300],
                })
                return

        console.print(f"  [red]⚠ Max iterations reached for step {step_num}[/red]")
        self.results.append({
            "step": step_num,
            "name": name,
            "status": "⚠ Max iterations",
            "summary": "Reached iteration limit",
        })


# ── CLI ────────────────────────────────────────────────────────────────────────
def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="MiMo Flow - AI Workflow Automator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  python main.py run workflow.yaml
  python main.py run workflow.yaml --var output_dir=/tmp/results
  python main.py examples
""",
    )
    sub = parser.add_subparsers(dest="command")

    p_run = sub.add_parser("run", help="Run a workflow from YAML file")
    p_run.add_argument("workflow", help="Path to YAML workflow file")
    p_run.add_argument("--var", action="append", help="Override context variables (key=value)")
    p_run.add_argument("--dry-run", action="store_true", help="Show workflow without executing")

    sub.add_parser("examples", help="Show example workflow YAML")

    args = parser.parse_args()

    if not MIMO_API_KEY:
        console.print("[red]Error: Set MIMO_API_KEY in .env[/red]")
        sys.exit(1)

    if args.command == "run":
        with open(args.workflow) as f:
            workflow = yaml.safe_load(f)

        # Apply variable overrides
        if args.var:
            for v in args.var:
                k, val = v.split("=", 1)
                workflow.setdefault("context", {})[k] = val

        if args.dry_run:
            console.print(Panel(yaml.dump(workflow, default_flow_style=False), title="Dry Run"))
            return

        agent = WorkflowAgent(workflow)
        agent.run()

    elif args.command == "examples":
        console.print(EXAMPLE_WORKFLOW)
    else:
        parser.print_help()


EXAMPLE_WORKFLOW = """# Example Workflow YAML
# ─────────────────────

name: "Project Setup"
description: "Set up a new Python project"

context:
  project_name: my-project
  output_dir: ./output

steps:
  - name: Create Directory
    task: "Create the directory structure for project '{{project_name}}' at '{{output_dir}}'. Create src/, tests/, and docs/ subdirectories."

  - name: Generate Files
    task: "Create a Python project at '{{output_dir}}/{{project_name}}' with: main.py (hello world), requirements.txt (requests, flask), and README.md."

  - name: Initialize Git
    task: "Initialize a git repository in '{{output_dir}}/{{project_name}}' and create a .gitignore file for Python projects."

  - name: Verify
    task: "List all files in '{{output_dir}}/{{project_name}}' and confirm the project structure looks correct."
"""


if __name__ == "__main__":
    main()
