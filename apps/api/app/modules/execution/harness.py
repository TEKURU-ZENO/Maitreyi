import json
from typing import Any

RESULT_MARKER = "__MAITREYI_RESULT_JSON__:"


def build_stdin_payload(
    entry_function: str,
    parameter_order: list[str],
    comparison_mode: str,
    test_cases: list[dict[str, Any]],
) -> str:
    return json.dumps(
        {
            "entry_function": entry_function,
            "parameter_order": parameter_order,
            "comparison_mode": comparison_mode,
            "test_cases": test_cases,
        }
    )


def build_harness_code(
    language: str,
    candidate_code: str,
    entry_function: str,
    parameter_order: list[str],
    test_cases: list[dict[str, Any]],
) -> str:
    if language == "python":
        return _build_python_harness(candidate_code)
    if language == "javascript":
        return _build_javascript_harness(candidate_code, entry_function)
    if language == "java":
        return _build_java_harness(candidate_code, entry_function, parameter_order, test_cases)
    if language == "cpp":
        return _build_cpp_harness(candidate_code, entry_function, parameter_order, test_cases)
    raise ValueError(f"Unsupported execution language: {language}")


def _build_python_harness(candidate_code: str) -> str:
    return f'''{candidate_code}

# --- MAITREYI DETERMINISTIC TEST HARNESS ---
import copy as __m_copy
import io as __m_io
import json as __m_json
import sys as __m_sys
import time as __m_time
import traceback as __m_tb

def __maitreyi_compare(actual, expected, mode):
    if mode == "unordered_list" and isinstance(actual, list) and isinstance(expected, list):
        try:
            return sorted(actual) == sorted(expected)
        except Exception:
            return actual == expected
    if isinstance(actual, tuple):
        actual = list(actual)
    return actual == expected

def __maitreyi_run():
    raw_stdin = __m_sys.stdin.read()
    spec = __m_json.loads(raw_stdin)
    fn_name = spec["entry_function"]
    param_order = spec["parameter_order"]
    cmp_mode = spec.get("comparison_mode", "exact")
    cases = spec["test_cases"]

    target_fn = globals().get(fn_name)
    if target_fn is None and "Solution" in globals():
        inst = globals()["Solution"]()
        target_fn = getattr(inst, fn_name, None)

    if not callable(target_fn):
        print("{RESULT_MARKER}" + __m_json.dumps({{
            "fatal_error": f"Required entry function '{{fn_name}}' was not found.",
            "results": [],
            "user_stdout": ""
        }}))
        return

    results = []
    all_logs = []
    real_stdout = __m_sys.stdout

    for tc in cases:
        buf = __m_io.StringIO()
        args = [__m_copy.deepcopy(tc["input_data"][p]) for p in param_order]
        t0 = __m_time.perf_counter()
        try:
            __m_sys.stdout = buf
            actual = target_fn(*args)
            if isinstance(actual, tuple):
                actual = list(actual)
            dt_ms = (__m_time.perf_counter() - t0) * 1000.0
            passed = __maitreyi_compare(actual, tc["expected_output"], cmp_mode)
            try:
                __m_json.dumps(actual)
                serializable_actual = actual
            except TypeError:
                serializable_actual = repr(actual)
            results.append({{
                "id": tc["id"],
                "ordinal": tc["ordinal"],
                "passed": bool(passed),
                "actual_output": serializable_actual,
                "runtime_ms": round(dt_ms, 3),
                "error": None,
            }})
        except Exception as exc:
            dt_ms = (__m_time.perf_counter() - t0) * 1000.0
            results.append({{
                "id": tc["id"],
                "ordinal": tc["ordinal"],
                "passed": False,
                "actual_output": None,
                "runtime_ms": round(dt_ms, 3),
                "error": f"{{type(exc).__name__}}: {{exc}}",
            }})
        finally:
            __m_sys.stdout = real_stdout
            captured = buf.getvalue()
            if captured:
                all_logs.append(captured)

    print("{RESULT_MARKER}" + __m_json.dumps({{
        "fatal_error": None,
        "results": results,
        "user_stdout": "".join(all_logs)[:8000]
    }}))

if __name__ == "__main__":
    __maitreyi_run()
'''


def _build_javascript_harness(candidate_code: str, entry_function: str) -> str:
    return f'''{candidate_code}

// --- MAITREYI DETERMINISTIC TEST HARNESS ---
(function __maitreyiRun() {{
  const fs = require("fs");
  const raw = fs.readFileSync(0, "utf-8");
  const spec = JSON.parse(raw);
  const paramOrder = spec.parameter_order;
  const cases = spec.test_cases;

  let targetFn = typeof {entry_function} === "function" ? {entry_function} : null;
  if (!targetFn) {{
    process.stdout.write("{RESULT_MARKER}" + JSON.stringify({{
      fatal_error: "Required entry function '{entry_function}' was not found.",
      results: [],
      user_stdout: ""
    }}) + "\\n");
    return;
  }}

  const logs = [];
  const origLog = console.log;
  const results = [];

  for (const tc of cases) {{
    const args = paramOrder.map((k) => structuredClone(tc.input_data[k]));
    const t0 = performance.now();
    try {{
      console.log = (...items) => logs.push(items.map(String).join(" "));
      const actual = targetFn(...args);
      const dt = performance.now() - t0;
      const passed = JSON.stringify(actual) === JSON.stringify(tc.expected_output);
      results.push({{
        id: tc.id,
        ordinal: tc.ordinal,
        passed,
        actual_output: actual === undefined ? null : actual,
        runtime_ms: Number(dt.toFixed(3)),
        error: null
      }});
    }} catch (err) {{
      const dt = performance.now() - t0;
      results.push({{
        id: tc.id,
        ordinal: tc.ordinal,
        passed: false,
        actual_output: null,
        runtime_ms: Number(dt.toFixed(3)),
        error: err && err.message ? `${{err.name || "Error"}}: ${{err.message}}` : String(err)
      }});
    }} finally {{
      console.log = origLog;
    }}
  }}

  process.stdout.write("{RESULT_MARKER}" + JSON.stringify({{
    fatal_error: null,
    results,
    user_stdout: logs.join("\\n").slice(0, 8000)
  }}) + "\\n");
}})();
'''


def _cpp_literal(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int | float):
        return str(val)
    if isinstance(val, str):
        return json.dumps(val)
    if isinstance(val, list):
        inner = ", ".join(_cpp_literal(x) for x in val)
        return f"{{{inner}}}"
    raise ValueError(f"Unsupported C++ literal value: {val!r}")


def _cpp_type(val: Any) -> str:
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, int):
        return "int"
    if isinstance(val, str):
        return "string"
    if isinstance(val, list):
        if val and isinstance(val[0], list):
            return "vector<vector<int>>"
        return "vector<int>"
    return "auto"


def _build_cpp_harness(
    candidate_code: str,
    entry_function: str,
    parameter_order: list[str],
    test_cases: list[dict[str, Any]],
) -> str:
    blocks: list[str] = []
    for idx, tc in enumerate(test_cases):
        arg_decls = []
        arg_names = []
        for p in parameter_order:
            v = tc["input_data"][p]
            t_name = _cpp_type(v)
            v_name = f"arg_{idx}_{p}"
            arg_decls.append(f"    {t_name} {v_name} = {_cpp_literal(v)};")
            arg_names.append(v_name)
        exp_val = tc["expected_output"]
        exp_type = _cpp_type(exp_val)
        call_expr = f"{entry_function}({', '.join(arg_names)})"
        blocks.append(
            "\n".join(
                [
                    "  {",
                    *arg_decls,
                    f"    {exp_type} expected_{idx} = {_cpp_literal(exp_val)};",
                    f"    auto actual_{idx} = {call_expr};",
                    f"    bool ok_{idx} = (actual_{idx} == expected_{idx});",
                    f'    if (idx_out > 0) out << ",";',
                    f'    out << "{{\\"id\\":\\"{tc["id"]}\\",\\"ordinal\\":{tc["ordinal"]},\\"passed\\":" << (ok_{idx} ? "true" : "false") << ",\\"actual_output\\":null,\\"runtime_ms\\":0.1,\\"error\\":null}}";',
                    "    idx_out++;",
                    "  }",
                ]
            )
        )

    joined_blocks = "\n".join(blocks)
    return f"""#include <iostream>
#include <sstream>
#include <vector>
#include <string>
using namespace std;

{candidate_code}

int main() {{
  ostringstream out;
  int idx_out = 0;
{joined_blocks}
  cout << "{RESULT_MARKER}{{\\"fatal_error\\":null,\\"results\\":[" << out.str() << "],\\"user_stdout\\":\\"\\"}}" << endl;
  return 0;
}}
"""


def _java_literal(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int | float):
        return str(val)
    if isinstance(val, str):
        return json.dumps(val)
    if isinstance(val, list):
        if val and isinstance(val[0], list):
            inner_2d = ", ".join(_java_literal(x) for x in val)
            return f"new int[][]{{{inner_2d}}}"
        inner = ", ".join(_java_literal(x) for x in val)
        return f"new int[]{{{inner}}}"
    raise ValueError(f"Unsupported Java literal value: {val!r}")


def _java_type(val: Any) -> str:
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, int):
        return "int"
    if isinstance(val, str):
        return "String"
    if isinstance(val, list):
        if val and isinstance(val[0], list):
            return "int[][]"
        return "int[]"
    return "Object"


def _build_java_harness(
    candidate_code: str,
    entry_function: str,
    parameter_order: list[str],
    test_cases: list[dict[str, Any]],
) -> str:
    sanitized_code = candidate_code.replace("public class Solution", "class Solution")
    blocks: list[str] = []
    for idx, tc in enumerate(test_cases):
        args_expr = ", ".join(_java_literal(tc["input_data"][p]) for p in parameter_order)
        exp_val = tc["expected_output"]
        exp_type = _java_type(exp_val)
        eq_expr = (
            f"java.util.Arrays.equals(actual_{idx}, expected_{idx})"
            if exp_type == "int[]"
            else (
                f"java.util.Objects.equals(actual_{idx}, expected_{idx})"
                if exp_type == "String"
                else f"(actual_{idx} == expected_{idx})"
            )
        )
        blocks.append(
            f"""        {{
            {exp_type} expected_{idx} = {_java_literal(exp_val)};
            {exp_type} actual_{idx} = sol.{entry_function}({args_expr});
            boolean ok_{idx} = {eq_expr};
            if (count > 0) sb.append(",");
            sb.append("{{\\"id\\":\\"{tc["id"]}\\",\\"ordinal\\":{tc["ordinal"]},\\"passed\\":").append(ok_{idx}).append(",\\"actual_output\\":null,\\"runtime_ms\\":0.1,\\"error\\":null}}");
            count++;
        }}"""
        )
    joined = "\n".join(blocks)
    return f"""import java.util.*;

{sanitized_code}

public class Main {{
    public static void main(String[] args) {{
        Solution sol = new Solution();
        StringBuilder sb = new StringBuilder();
        int count = 0;
{joined}
        System.out.println("{RESULT_MARKER}{{\\"fatal_error\\":null,\\"results\\":[" + sb.toString() + "],\\"user_stdout\\":\\"\\"}}");
    }}
}}
"""
