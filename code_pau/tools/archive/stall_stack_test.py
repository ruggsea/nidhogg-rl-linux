"""Test that a stall leaves the STACK in the log, not only the stage name.

Run:  python3 tools/stall_stack_test.py code_pau/train_win.py
      python3 tools/stall_stack_test.py <(git show HEAD:code_pau/train_win.py)   # the falsifier

The source is extracted and exec'd with stubs, so the test exercises the handler that ships rather
than a copy of it. Two cases: a stream with no fileno (the fallback path) and a real file (the direct
path). Both must end with the STALL line, at least one stack frame, and exit 3.
"""
import ast, io, os, sys, tempfile, time, types

src = open(sys.argv[1]).read()
tree = ast.parse(src)
fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_alarm")
body = ast.get_source_segment(src, fn)


def run(sink, label):
    exited = []
    ns = {"time": time, "os": types.SimpleNamespace(_exit=lambda code: exited.append(code),
                                                    close=os.close, unlink=os.unlink),
          "sys": sys, "io": io,
          "_ORIG_OUT": [sink], "_LAST_OUT": [time.time() - 12.0],
          "_STAGE": ["acquire: identity test"], "_STAGE_T": [time.time() - 300.0],
          "STALL_S": 420.0, "STAGE_MAX": 300.0}
    exec(compile(body, "<train_win._alarm>", "exec"), ns)
    ns["_alarm"](14, None)
    text = sink.getvalue() if hasattr(sink, "getvalue") else open(sink.name).read()
    ok = ("STALL stage=acquire: identity test" in text and 'File "' in text
          and "line " in text and exited == [3])
    print(f"{label}: STALL line={'STALL stage=' in text} stack frames={text.count('File "')} "
          f"exited={exited} -> {'OK' if ok else 'FAIL'}")
    return ok


a = run(io.StringIO(), "stream without fileno (fallback)")
f = tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False)
b = run(f, "real file (direct)")
f.close()
os.unlink(f.name)
sys.exit(0 if (a and b) else 1)
