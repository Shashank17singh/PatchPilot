<div align="center">

# PatchPilot - Agentic C++ Bug Repair & Verification

**A command-line AI agent that repairs C and C++ bugs from plain-English descriptions and verifies every fix with your own build and tests**

![Python](https://img.shields.io/badge/Python-Coding%20Agent-3776AB?style=for-the-badge&logo=python&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-g%2B%2B%20%2F%20CMake-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-Multi--Provider-000000?style=for-the-badge&logo=ollama&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20Demo-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)

</div>

---

![PatchPilot System Architecture](PatchPilot.jpg)

> **Live Deployments:**
> * **Interactive Streamlit App:** [patchpilots.streamlit.app](https://patchpilots.streamlit.app/)

## Verified scope and validation

- **Functional / data scope:** The [benchmark cases](benchmarks/cases/) contain **10 seeded C++ bug scenarios**, each with a hidden verification test. The benchmark harness reports pass outcomes, calls, tokens and duration.
- **Automated validation:** 276 pytest tests passed in the Python 3.11 matrix job; the other matrix test jobs also succeeded ([GitHub Actions run, 2026-12-18](https://github.com/Shashank17singh/PatchPilot/actions/runs/50379975045), commit `3e2b411`). No measured statement or branch coverage percentage was verified.
- **Measurement limits:** The case count measures benchmark scope, not model repair success. No committed completed per-model benchmark run was found; no success-rate claim is made.

## Overview

PatchPilot repairs small bugs in C and C++ projects. You describe the problem in ordinary language, and an LLM searches the code, reads it and proposes edits through a small set of tools. Each edit appears as a diff and waits for your approval. PatchPilot then builds the project with g++, Make or CMake and runs your tests, and any failure goes back to the model for the next attempt. If no attempt succeeds, every file is restored exactly as it was.

The CLI works with Groq, OpenRouter, Gemini, Cheaper Inference, FreeAI and local models through Ollama. Ten seeded bugs make up a benchmark for comparing models, and a confirmed fix can be exported as a patch or committed to git.

---

## Architecture Overview

```mermaid
graph TD
    subgraph "Interfaces"
    A[Command Line] --> C
    B[Streamlit Web Demo] --> C
    end

    subgraph "Agent Loop"
    C{Coding Agent} -->|tool calls| D[Search and Edit Tools]
    D --> E[Diff Approval]
    E -->|approved| F[Confined Workspace]
    E -->|rejected| C
    end

    subgraph "LLM Providers"
    C <--> G[Groq / OpenRouter / Gemini / Cheaper Inference / FreeAI / Ollama]
    end

    subgraph "Verification"
    F --> H[g++ / Make / CMake]
    H --> I[--test-cmd / CTest / make test]
    B -.->|hosted runs only| J[Bubblewrap Sandbox]
    end

    subgraph "Outcome"
    I -->|tests pass| K[Keep the Fix]
    I -->|tests fail| C
    K --> L[Patch File / Git Commit]
    C -->|attempts used up| M[Restore Every File]
    end

    classDef io fill:#f9f0ff,stroke:#8a2be2,stroke-width:2px,color:#000;
    classDef core fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#000;
    classDef logic fill:#e8f5e9,stroke:#388e3c,stroke-width:2px,color:#000;
    classDef llm fill:#fff3e0,stroke:#f57c00,stroke-width:2px,color:#000;

    class A,B,K,L,M io;
    class C,D,E,F core;
    class H,I,J logic;
    class G llm;
```

---

## Features

| Component                  | Description                                                                                                                                                                      |
| -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Edit Approval**          | Each proposed edit is shown as a full unified diff and needs a `y` before it is written. Any other answer, including closed input, refuses it. `--yes` skips the question.       |
| **Multi-Line Editing**     | `replace_range`, `insert_lines` and `delete_lines` join `replace_line`, so the model can add a missing brace or rewrite a block. CRLF endings and final newlines are preserved.  |
| **Pluggable Verification** | Detects CMake and Make projects and falls back to plain g++. With `--test-cmd`, CTest or `make test`, the test result decides whether a fix worked and you are not asked.                                   |
| **Baseline Check**         | Tests run once before any edit. Tests that already pass cannot prove a fix, so PatchPilot warns you and asks. Failing tests give the model its starting point. |
| **Automatic Rollback**     | Failed, interrupted or crashed runs restore every file byte for byte.                                                                                                            |
| **LLM Providers**          | Six CLI providers share one `LLMClient` protocol, including the Gemini thought signatures that its tool calling requires. |
| **Benchmark Suite**        | Ten seeded bugs, each judged by a hidden test the model cannot see or edit. Reports success rate, tokens, calls and time for each model.                                              |
| **Git Integration**        | `--patch-file` writes a patch that `git apply` accepts. `--commit` commits only the fixed files and refuses if they held uncommitted work of yours.                              |
| **Web Demo**               | A Streamlit page where visitors use their own API key. Code runs only inside a Bubblewrap sandbox. Without a working sandbox, the demo proposes a diff and runs nothing.                          |

---

## Technology Stack

| Component            | Technologies                                                   |
| :------------------- | :------------------------------------------------------------- |
| **Language**         | Python 3.10+, targeting C and C++ projects                     |
| **LLM Inference**    | `groq` and `openai` (for the other providers)                  |
| **Default Model**    | `openai/gpt-oss-120b` on Groq                                  |
| **Build and Test**   | `g++`, `make`, `cmake`, `ctest`, any shell command             |
| **Version Control**  | `git`, unified diffs with `difflib`                            |
| **Web Interface**    | `Streamlit`                                                    |
| **Sandboxing**       | `bubblewrap`, `prlimit`                                        |
| **Testing**          | `Pytest`, Streamlit `AppTest`, `httpx` mock transport          |
| **Quality & CI**     | `Ruff`, `Mypy` (strict), `pre-commit`, GitHub Actions          |
| **Packaging**        | `uv`, `hatchling`, `Docker`                                    |

---

## Project Structure

```text
PatchPilot/
├── src/patchpilot/
│   ├── __init__.py             # Package version
│   ├── __main__.py             # python -m patchpilot entry point
│   ├── agent.py                # Attempt loop, approval, verdicts, rollback
│   ├── benchmark.py            # Benchmark runner and report (patchpilot-bench)
│   ├── cli.py                  # Flags, configuration, patch and commit output
│   ├── config.py               # Providers and settings from the environment
│   ├── diffs.py                # Unified diffs that git apply accepts
│   ├── errors.py               # Exception hierarchy with exit codes
│   ├── gitops.py               # Local commits that leave other work alone
│   ├── llm.py                  # LLMClient protocol and provider clients
│   ├── prompts.py              # System prompt and feedback messages
│   ├── sandbox.py              # Bubblewrap compile-and-run for hosted use
│   ├── tools.py                # Model-facing search and edit tools
│   ├── ui.py                   # Terminal input and output
│   ├── verifier.py             # g++, Make, CMake and test command verifiers
│   ├── web.py                  # Web demo logic, free of Streamlit
│   └── workspace.py            # Confined file access, snapshots and restore
├── webapp/
│   ├── app.py                  # Streamlit page
│   ├── requirements.txt        # Python dependencies for Community Cloud
│   └── packages.txt            # g++ and bubblewrap for Community Cloud
├── benchmarks/
│   ├── cases/                  # Ten seeded bugs with hidden tests
│   └── results/                # Saved benchmark reports
├── examples/cpp_demo/          # A correct C++ program to practise on
├── tests/                      # Unit and end-to-end tests (no network needed)
├── .github/workflows/ci.yml    # Lint, types and tests on push
├── .env.example                # Environment variable template
├── .pre-commit-config.yaml     # Git hooks for formatting and linting
├── CHANGELOG.md                # Release history
├── CONTRIBUTING.md             # Development setup and guidelines
├── Dockerfile                  # Container with the C++ toolchain
├── LICENSE                     # MIT
├── Makefile                    # Developer commands (install, test, lint)
├── pyproject.toml              # Project metadata and tooling
└── uv.lock                     # Locked dependencies
```

---

## Setup and Installation

### 1. Environment Initialization

```bash
git clone https://github.com/Shashank17singh/PatchPilot.git
cd PatchPilot
uv sync                          # or: python -m venv .venv && pip install -e .
```

You also need `g++` on your `PATH`. Without it PatchPilot still edits code but skips compiling.

### 2. Configure Environment Variables

Create your `.env` file and add a key for your provider (a free Groq key is available at [console.groq.com/keys](https://console.groq.com/keys)):

```bash
cp .env.example .env             # PowerShell: Copy-Item .env.example .env
```

```env
GROQ_API_KEY=your_api_key_here
```

### 3. Fix a Bug

PatchPilot edits files in place, so try it on a copy of the demo. Introduce a bug first, for example change `return a + b;` to `return a - b;`:

```bash
cp -r examples/cpp_demo /tmp/demo    # PowerShell: Copy-Item -Recurse examples\cpp_demo $env:TEMP\demo
uv run patchpilot /tmp/demo
```

PatchPilot lists the files it found and asks you to describe the bug. Every edit is then shown for approval:

```text
[step 3] TOOL CALLED -> replace_line
           args: {'path': 'main.cpp', 'line_number': 25, 'new_line': 'return a + b;'}
           proposed edit to main.cpp:
           | diff --git a/main.cpp b/main.cpp
           | --- a/main.cpp
           | +++ b/main.cpp
           | @@ -22,7 +22,7 @@
           |  }
           |
           |  int add(int a, int b) {
           | -    return a - b;
           | +    return a + b;
           |  }
           |
           |  // Returns n! for small non-negative n.
Apply this edit? (y/n): y
```

### 4. Let Tests Decide

Give PatchPilot a command that fails while the bug exists, and it will check its own work:

```bash
patchpilot my_project --test-cmd "./run_tests.sh"      # exit code 0 means fixed
patchpilot my_cmake_project                            # CMake detected, CTest runs by itself
patchpilot my_make_project                             # Make detected, runs a test or check target
patchpilot my_project --build none --test-cmd "make check"
```

`--build` accepts `auto`, `g++`, `make`, `cmake` or `none`. With a test command and no build system, the test command alone is used, since it has to build the code itself. CMake builds go to `.patchpilot-build/` inside the project, which ignores itself in git, so `ctest --test-dir .patchpilot-build` works as a test command.

### 5. Choose a Provider

```bash
patchpilot my_project --provider gemini
patchpilot my_project --provider openrouter --model openai/gpt-oss-120b
patchpilot my_project --provider cheaper-inference --model gpt-4.1-mini
patchpilot my_project --provider freeai --model auto/coding:free
patchpilot my_project --provider ollama --model gpt-oss:20b    # local, needs no key
```

### 6. Keep the Fix

```bash
patchpilot my_project --patch-file fix.patch    # then: git apply fix.patch
patchpilot my_project --commit                  # commits locally, never pushes
```

`--commit` commits only the files the fix changed. If one of them already held uncommitted work, PatchPilot leaves the fix in your working tree and skips the commit.

### 7. Run the Benchmark

```bash
uv run patchpilot-bench --models groq
uv run patchpilot-bench --models groq,gemini,ollama:gpt-oss:20b --repeat 3
uv run patchpilot-bench --models groq --only missing_brace,header_bug
```

Run it from the repository root. Reports are saved to `benchmarks/results/`.

### 8. Run the Web Demo

```bash
uv sync --extra web
uv run streamlit run webapp/app.py
```

---

## Running the Tests

Execute automated tests and code quality checks:

```bash
make install      # Installs the app and all development dependencies
make lint         # Runs Ruff and checks formatting
make typecheck    # Runs Mypy in strict mode
make test         # Runs the Pytest suite
```

Tests use a scripted model, so they need no API key or network. Tests that need `g++`, `make`, `cmake` or a working Bubblewrap are skipped when those are missing. See [CONTRIBUTING.md](CONTRIBUTING.md) to get involved.

### Exit Codes

| Code | Meaning                                                    |
| ---- | ---------------------------------------------------------- |
| 0    | Bug fixed, or nothing to do                                |
| 1    | Bug not fixed, or a runtime failure (such as an API error) |
| 2    | Invalid configuration or workspace                         |
| 130  | Interrupted with Ctrl+C                                    |

---

## Configuration

Settings come from environment variables, or from a `.env` file in the current directory or any parent directory. Command-line flags take precedence.

| Variable                     | Default                     | Purpose                                                      |
| ---------------------------- | --------------------------- | ------------------------------------------------------------ |
| `PATCHPILOT_PROVIDER`        | `groq`                      | `groq`, `openrouter`, `gemini`, `cheaper-inference`, `freeai` or `ollama` |
| `GROQ_API_KEY`               | none                        | Key for Groq                                                 |
| `OPENROUTER_API_KEY`         | none                        | Key for OpenRouter                                           |
| `GEMINI_API_KEY`             | none                        | Key for Gemini                                               |
| `CHEAPER_INFERENCE_API_KEY`  | none                        | Key for Cheaper Inference (paid requests)                     |
| `FREEAI_API_KEY`             | none                        | Key for FreeAI                                               |
| `OLLAMA_BASE_URL`            | `http://localhost:11434/v1` | Address of your Ollama server                                |
| `PATCHPILOT_MODEL`           | the provider's default      | Model identifier                                             |
| `PATCHPILOT_MAX_ATTEMPTS`    | `3`                         | Fix attempts before giving up and rolling back               |
| `PATCHPILOT_MAX_STEPS`       | `10`                        | Tool-calling steps allowed per attempt                       |
| `PATCHPILOT_RUN_TIMEOUT`     | `10`                        | Seconds the compiled program may run during verification     |
| `PATCHPILOT_COMMAND_TIMEOUT` | `300`                       | Seconds each Make, CMake or test command may run             |
| `PATCHPILOT_LOG_LEVEL`       | `WARNING`                   | Diagnostic logging on stderr (`DEBUG`, `INFO`, ...)          |

Default models are `openai/gpt-oss-120b` on Groq and OpenRouter, `gemini-3.8-flash` on Gemini and `gpt-oss:20b` on Ollama.

The CLI and benchmark also support two hosted presets. Cheaper Inference defaults to `gpt-4.1-mini` and requests model lock for the selected model. FreeAI defaults to `auto/coding:free`, which can select different models across calls. Choose a model with function calling if you override either default. Both presets require a dedicated key and fixed endpoint. Unset `OPENAI_CUSTOM_HEADERS` before using them.

These services and their upstream providers can receive source code and tool output. Some [FreeAI providers](https://www.freeai.com/privacy) may use prompts for training. Use only code you can share.

---

## Deployment

### Docker

The image bundles g++, Make, CMake and git, so the host needs only Docker. Mount your project at `/workspace`. `-it` is required because PatchPilot prompts interactively.

```bash
docker build -t patchpilot .
docker run --rm -it \
  --env-file .env \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/my_cpp_project:/workspace" \
  patchpilot
```

### Streamlit Community Cloud

1. Open [share.streamlit.io](https://share.streamlit.io) and choose **Create app**, then **From existing repo**.
2. Select your repository, branch `main` and main file path `webapp/app.py`.
3. Click **Deploy**. Dependencies install from `webapp/requirements.txt` and `webapp/packages.txt`.

The app needs no secrets, because visitors enter their own API key. The key lasts for the session and is never written to disk. The sidebar shows whether the sandbox is active. If the platform does not allow Bubblewrap, the demo still proposes diffs but compiles nothing.

---

## Benchmark Results

No results are published yet. Scores depend heavily on the model, so run the suite yourself:

```bash
uv run patchpilot-bench --models groq --repeat 3
```

Each of the ten cases gets up to 3 attempts of 10 steps, and only its hidden test decides success. The Markdown report in `benchmarks/results/` gives the success rate, average tokens, LLM calls and time for each model, plus a pass count per case. `tests/test_benchmark.py` proves that every seeded bug fails its hidden test and that its reference fix passes, with no model involved.

---

## Security Notes

### What PatchPilot Protects

- The model can only read and edit `.c`, `.cc`, `.cpp`, `.h` and `.hpp` files inside the project. Paths that escape it (`../`, absolute paths, symlinks pointing outside) and directories such as `.git`, `.venv` and `build` are refused.
- Nothing is written without your approval unless you pass `--yes`. Closed input counts as a refusal.
- Every code file is snapshotted before the first edit and restored if all attempts fail, if you press Ctrl+C, or if the API fails mid-run.
- `--commit` never pushes, and never sweeps your uncommitted work into its commit.

### Risks on Your Machine

- The command line compiles and runs model-written code with your user's permissions, and so do your Make, CMake and test commands. Run time is limited, but there is no sandbox. Read the diffs, avoid `--yes` on code you do not trust, and use Docker for untrusted projects.
- Unless you use Ollama, your source code goes to your LLM provider as part of the conversation. Do not point PatchPilot at code you are not allowed to share.

### The Hosted Web Demo

- Compiling and running both happen inside Bubblewrap. Compiling needs it too, because `#include "/proc/self/environ"` could put server secrets into compiler errors.
- The sandbox has no network, no capabilities, an empty environment and its own PID namespace. CPU time, memory, file size and process count are capped, and output is size-limited.
- `sandbox_available()` starts a real sandboxed compiler to confirm that Bubblewrap works on the server. If that fails, the demo compiles and runs nothing, and there is no unsandboxed fallback.
- Run limits apply per browser session, so a visitor can reset them by opening a new one. Bubblewrap shares the host kernel, so it isolates less than a virtual machine does.

---

## Operational Considerations & Limitations

- **Language Scope & Compilation Units**: The patching agent is specialized for C and C++ codebases, focusing on precise algorithmic fixes, memory bug remediation, and semantic code corrections across existing project compilation units.
- **Build System Integration**: Direct `g++` compilation mode is optimized for single-directory components and benchmark targets; larger multi-module codebases should specify Make, CMake, or a custom `--test-cmd` verification command.
- **Verification Harnesses**: Fix verification relies on deterministic unit test harnesses, hidden validation suites, or interactive human review of unified patch diffs prior to committing changes.
- **Scope Invariants & Metaprogramming**: Modification tools are strictly scoped to source and header files (`.c`, `.cc`, `.cpp`, `.h`, `.hpp`) to preserve existing project invariants; build-system metaprogramming files (`Makefile`, `CMakeLists.txt`) are excluded from automated edits.
- **LLM Reasoning & Tool Calling**: Patch synthesis and verification accuracy benefit from models with high tool-calling fidelity (such as Claude 3.5 Sonnet, GPT-4o, or fine-tuned coding models) to ensure structured JSON action schemas.

---

## Deep Codebase Analysis

| File                           | Purpose / Details                                                                                                   |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------- |
| `src/patchpilot/agent.py`      | Runs the baseline check, attempt cycles and tool loop; shows diffs for approval; decides verdicts; rolls back.      |
| `src/patchpilot/benchmark.py`  | Loads cases, runs each on a private copy, judges with the hidden test, writes JSON and Markdown reports.            |
| `src/patchpilot/cli.py`        | Parses flags, validates configuration before prompting, and exports or commits a confirmed fix.                     |
| `src/patchpilot/config.py`     | Provider table and immutable settings read from the environment.                                                    |
| `src/patchpilot/diffs.py`      | Builds unified diffs that preserve CRLF and missing final newlines, so `git apply` reproduces exact bytes.           |
| `src/patchpilot/errors.py`     | Exception hierarchy where each error carries its exit code.                                                         |
| `src/patchpilot/gitops.py`     | Finds uncommitted files, commits named paths only, and builds commit messages.                                      |
| `src/patchpilot/llm.py`        | `LLMClient` protocol, Groq and OpenAI-compatible clients, and replay of Gemini and OpenRouter provider data.        |
| `src/patchpilot/prompts.py`    | System prompt and the feedback sent after build failures, test failures and rejected fixes.                         |
| `src/patchpilot/sandbox.py`    | Bubblewrap command construction, the live availability probe and the sandboxed verifier.                            |
| `src/patchpilot/tools.py`      | Six model-facing tools, tool schemas, line-ending handling and the approval gate every edit passes through.         |
| `src/patchpilot/ui.py`         | `UserInterface` protocol and the terminal implementation.                                                           |
| `src/patchpilot/verifier.py`   | g++, Make, CMake and test command verifiers, process-tree timeouts and build system detection.                      |
| `src/patchpilot/web.py`        | Upload validation, limited settings, expected-output checks and the throwaway run behind the web demo.              |
| `src/patchpilot/workspace.py`  | Path confinement, line-preserving reads and writes, snapshots, restore and diffs.                                   |
| `webapp/app.py`                | Streamlit page: demo, paste or upload input, bring-your-own key, live log, diff and patch download.                 |
| `benchmarks/cases/`            | Ten bugs covering logic, types, syntax, state, hangs and multi-file fixes, each with a reference fix.               |
| `examples/cpp_demo/main.cpp`   | A correct program that prints each result beside its expected value.                                                |
| `tests/test_agent.py`          | Agent loop, feedback, rollback and model misbehaviour, driven by a scripted model.                                  |
| `tests/test_agent_features.py` | Edit approval, automated verdicts, baseline checks and provider data replay.                                        |
| `tests/test_app.py`            | Headless Streamlit `AppTest` scenarios.                                                                             |
| `tests/test_benchmark.py`      | Proves every case fails before its reference fix and passes after, plus scoring and reports.                        |
| `tests/test_build_systems.py`  | Build detection, process-tree timeouts, and real Make, CMake and CTest runs.                                        |
| `tests/test_git.py`            | Checks exported patches with real `git apply` and commit safety with real repositories.                            |
| `tests/test_llm.py`            | Runs the real SDK against a mock HTTP transport, including the thought signature round trip.                        |
| `tests/test_multiline_tools.py` | Multi-line edits, line endings, invalid ranges and approval on every edit tool.                                    |
| `tests/test_sandbox.py`        | Sandbox command checks, plus real isolation tests for secrets, files, network and runaway output.                   |
| `tests/test_web.py`            | Upload validation, the no-sandbox guarantee and web run behaviour.                                                  |
| `.github/workflows/ci.yml`     | Runs Ruff, Mypy and Pytest on Python 3.10 to 3.13, and fails if the sandbox tests cannot run.                       |
| `Dockerfile` / `.dockerignore` | Slim Python image with the C++ toolchain, running as a non-root user.                                               |
| `Makefile`                     | Developer commands for installing, testing, linting and running the demo.                                           |
| `.pre-commit-config.yaml`      | Pre-commit hooks for formatting and linting.                                                                        |
| `CONTRIBUTING.md`              | Development setup, plus how to add a benchmark case or an LLM provider.                                             |
| `CHANGELOG.md`                 | Release history.                                                                                                    |
| `pyproject.toml` / `uv.lock`   | Project metadata, console scripts, extras, tool configuration and locked dependencies.                              |

---

## License

This project is licensed under the [MIT License](LICENSE).
