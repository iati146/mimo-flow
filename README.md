## 🔄 MiMo Workflow Automator

![Python](https://img.shields.io/badge/Python-3.9+-blue?logo=python)
![License](https://img.shields.io/badge/License-MIT-green)
![MiMo](https://img.shields.io/badge/Powered%20by-MiMo-orange)

> AI-powered task and workflow automation agent powered by **Xiaomi MiMo AI**. Define workflows in YAML, and the AI agent executes them step by step with tool calling.

### ✨ Features

- **YAML Workflows** — Define multi-step workflows in simple YAML format
- **AI Tool Calling** — MiMo decides which tools to use at each step
- **8 Built-in Tools** — File ops, shell commands, HTTP requests, search
- **Context Passing** — Results from previous steps feed into later ones
- **Variable Templates** — Use `{{variable}}` syntax in tasks
- **Rich Terminal UI** — Beautiful CLI output with progress tracking
- **Dry Run** — Preview workflows before executing

### 🚀 Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your MiMo API key

# View example workflows
python main.py examples

# Run a workflow
python main.py run workflow.yaml

# Dry run (preview only)
python main.py run workflow.yaml --dry-run

# Override variables
python main.py run workflow.yaml --var project_name=my-app --var output_dir=/tmp
```

### 📖 Workflow YAML Format

```yaml
name: "My Workflow"
description: "Description of what this workflow does"

context:
  key: value  # Variables available via {{key}}

steps:
  - name: Step Name
    task: "Natural language description of what to do. Use {{key}} for variables."

  - name: Next Step
    task: "This step can reference results from previous steps."
```

### 🔧 Available Tools

| Tool | Description |
|------|-------------|
| `read_file` | Read file contents |
| `write_file` | Create or overwrite files |
| `list_directory` | List files with glob patterns |
| `run_shell` | Execute shell commands |
| `http_request` | Make HTTP GET/POST requests |
| `copy_file` | Copy files or directories |
| `move_file` | Move/rename files |
| `search_files` | Regex search in files (grep) |

### ⚙️ Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `MIMO_API_KEY` | — | Your MiMo API key |
| `MIMO_BASE_URL` | `https://api.xiaomimo.com/v1` | API base URL |
| `MIMO_MODEL` | `mimopro/mimo-v2.5` | Chat model with tool calling |

### 📄 License

MIT © Xiaomi MiMo Showcase
