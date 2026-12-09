// Client-side Python runner using Pyodide WebAssembly (zero server load for "Run Code").
let pyodidePromise = null;

async function ensurePyodide(statusEl) {
  if (!pyodidePromise) {
    if (statusEl) statusEl.textContent = "Loading Python (Pyodide) runtime...";
    pyodidePromise = (async () => {
      if (!window.loadPyodide) {
        await new Promise((resolve, reject) => {
          const script = document.createElement("script");
          script.src = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js";
          script.onload = resolve;
          script.onerror = reject;
          document.head.appendChild(script);
        });
      }
      const pyodide = await window.loadPyodide();
      if (statusEl) statusEl.textContent = "Pyodide ready (runs in browser)";
      return pyodide;
    })();
  }
  return pyodidePromise;
}

window.runPythonInPyodide = async function (code, stdinText, consoleId, statusId) {
  const consoleEl = document.getElementById(consoleId);
  const statusEl = document.getElementById(statusId);
  consoleEl.textContent = "Running...";
  try {
    const pyodide = await ensurePyodide(statusEl);
    const lines = (stdinText || "").split(/\r?\n/);
    let lineIndex = 0;

    pyodide.globals.set("__sutrakaksh_code__", code);
    pyodide.globals.set("__sutrakaksh_stdin_lines__", lines);

    const output = await pyodide.runPythonAsync(`
import io, sys, builtins

_buf = io.StringIO()
_old_out, _old_err = sys.stdout, sys.stderr
_old_input = builtins.input
_lines = list(__sutrakaksh_stdin_lines__)
_idx = 0

def _mock_input(prompt=""):
    global _idx
    if prompt:
        _buf.write(str(prompt))
    if _idx >= len(_lines):
        raise EOFError("EOF when reading a line")
    val = _lines[_idx]
    _idx += 1
    return val

sys.stdout = _buf
sys.stderr = _buf
builtins.input = _mock_input

try:
    exec(compile(__sutrakaksh_code__, "<main.py>", "exec"), {"__name__": "__main__"})
except Exception as exc:
    import traceback
    traceback.print_exc()
finally:
    sys.stdout = _old_out
    sys.stderr = _old_err
    builtins.input = _old_input

_buf.getvalue()
`);
    consoleEl.textContent = output || "(Program finished with no output)";
  } catch (err) {
    consoleEl.textContent = "Runtime setup error: " + err;
  }
};
