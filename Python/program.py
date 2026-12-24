"""ArcaneNexus application script entry. Started by the host, no plugin hooks."""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arcane import app
from arcane.objects import bind, packet, pipe_transport, read_packet


def main(source, output):
    def send(parts):
        output.writelines(parts)
        output.flush()

    config, code = read_packet(source)
    project = config["environment"] == "project"
    if config.get("packages"):
        sys.path.append(config["packages"])
    send(packet({"started": sys.executable, "version": sys.version.split()[0]}, b""))
    out, err = io.StringIO(), io.StringIO()
    reply = {"ok": False}
    with bind(pipe_transport(source, send)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            path = config.get("path") or "<arcane>"
            sys.argv = [path]
            params = config.get("params", {})
            initial = {"app": app, "params": params}
            if not project:
                sys.path.insert(0, os.getcwd())
            if config.get("path") and not project:
                sys.path.insert(0, str(Path(path).resolve().parent))
                values = runpy.run_path(path, init_globals=initial, run_name="__main__")
            else:
                values = dict(initial, __name__="__main__", __file__=path)
                exec(compile(code, path, "exec"), values)
            result = values.get("result")
            json.dumps(result, allow_nan=False)
            reply.update(ok=True, result=result)
        except SystemExit as exit_request:
            reply.update(ok=exit_request.code in (None, 0), exit_code=exit_request.code
                         if isinstance(exit_request.code, int) else str(exit_request.code))
        except BaseException as error:
            reply.update(error=str(error), exception=type(error).__name__, traceback=traceback.format_exc())
    reply.update(stdout=out.getvalue(), stderr=err.getvalue())
    send(packet({"finished": reply}, b""))


if __name__ == "__main__":
    # Keep native writes and child processes off the script protocol.
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as wire, os.fdopen(os.dup(sys.stdin.fileno()), "rb") as source:
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        with open(os.devnull, "rb") as empty:
            os.dup2(empty.fileno(), sys.stdin.fileno())
        main(source, wire)
