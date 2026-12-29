#!/usr/bin/env python3
"""
glmcp.py - minimal client for the Gearlynx MCP server over HTTP, used to run
and test the BASIC cartridge headless.

    glmcp.py tools                         list tool names
    glmcp.py call <tool> [json-args]       call a tool, print the result
    glmcp.py boot <rom> [bios]             load BIOS (default LYNXBOOT.IMG in
                                           the repo root) and ROM, run
    glmcp.py type "text"                   send text as serial input
                                           ("\\r" for return)
    glmcp.py log                           print the debug output lines
    glmcp.py screen out.png                save a screenshot
    glmcp.py session <rom> <inputfile>     boot, feed lines, print output
    glmcp.py terminal [rom]                interactive terminal: what you type
                                           goes to BASIC, what BASIC prints is
                                           shown (boots rom first if given)
    glmcp.py save FILE                     SAVE: record the tape BASIC sends
                                           (UART trace) to FILE
    glmcp.py load FILE                     LOAD: play FILE back as serial
                                           input (see lynxtape.py for FILE)

type, session, terminal, save and load need a ROM built with the serial
driver, and its symbol file next to it (basic.sym, loaded by Gearlynx): input
goes into the driver's serial receive buffer.

Start Gearlynx with:  gearlynx --mcp-http --headless --portable
(or with a GUI:       gearlynx --mcp-http build/basic.lnx)LIST

Environment:
    GEARLYNX_MCP        server URL (default http://127.0.0.1:7777/mcp)
    GEARLYNX_MCP_TOKEN  bearer token; required when Gearlynx is bound to a
                        non-loopback address (it reads GEARLYNX_MCP_HTTP_TOKEN)
    GEARLYNX_MCP_HOST   value for the HTTP Host header if it must differ from
                        the URL (Gearlynx requires "ip:port" of the interface
                        the connection arrives on)
Note: file paths given to boot/load_media are interpreted by Gearlynx, i.e.
on the machine where the emulator runs.
"""
import base64
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lynxtape import find_tape, tape_info      # noqa: E402

URL = os.environ.get("GEARLYNX_MCP", "http://127.0.0.1:7777/mcp")
TOKEN = os.environ.get("GEARLYNX_MCP_TOKEN")
HOST = os.environ.get("GEARLYNX_MCP_HOST")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RXBUF = 0x0300              # serial receive ring buffer, as in src/basic.src

_id = 0
_protocol = "2025-11-25"


def rpc(method, params=None):
    global _id, _protocol
    _id += 1
    body = json.dumps({"jsonrpc": "2.0", "id": _id, "method": method, "params": params or {}}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if method != "initialize":
        headers["MCP-Protocol-Version"] = _protocol
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    if HOST:
        headers["Host"] = HOST
    req = urllib.request.Request(URL, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read().decode()
    except urllib.error.HTTPError as e:
        hint = {
            401: "set GEARLYNX_MCP_TOKEN to the value of GEARLYNX_MCP_HTTP_TOKEN used by Gearlynx",
            403: "Gearlynx requires the Host header to be the ip:port it received the connection on; "
                 "use that IP in GEARLYNX_MCP or set GEARLYNX_MCP_HOST=ip:port",
            404: "the URL path must be /mcp",
        }.get(e.code, "")
        raise SystemExit("HTTP %d from %s%s" % (e.code, URL, (" - " + hint) if hint else ""))
    except urllib.error.URLError as e:
        raise SystemExit("cannot reach %s (%s) - is Gearlynx running with --mcp-http and bound to a reachable address?" % (URL, e.reason))
    if data.startswith("event:") or data.startswith("data:"):
        data = "".join(l[5:] for l in data.splitlines() if l.startswith("data:"))
    resp = json.loads(data)
    if "error" in resp:
        raise RuntimeError(resp["error"])
    return resp["result"]


def init():
    global _protocol
    res = rpc("initialize", {"protocolVersion": _protocol, "capabilities": {},
                             "clientInfo": {"name": "glmcp", "version": "0.1"}})
    _protocol = res.get("protocolVersion", _protocol)


def call(tool, args=None):
    res = rpc("tools/call", {"name": tool, "arguments": args or {}})
    out = []
    for c in res.get("content", []):
        if c.get("type") == "text":
            txt = c["text"]
            try:
                out.append(json.loads(txt))
            except ValueError:
                out.append(txt)
        else:
            out.append(c)
    return out[0] if len(out) == 1 else out


def read_mem(addr, size):
    r = call("read_memory", {"area": 0, "offset": "%04X" % addr, "size": size})
    return mem_bytes(r)


def write_bytes(addr, data):
    r = call("write_memory", {"area": 0, "offset": "%04X" % addr, "bytes": bytes(data).hex(" ")})
    if not (isinstance(r, dict) and r.get("success")):
        raise RuntimeError("write_memory failed: %r" % (r,))


def symbol(name):
    r = call("lookup_symbol_by_name", {"name": name})
    matches = r.get("matches") if isinstance(r, dict) else None
    if not matches:
        raise SystemExit("symbol %s not found: this needs a ROM built with the serial driver "
                         "and its .sym file next to it" % name)
    return int(matches[0]["address"].lstrip("$"), 16)


def mem_bytes(r):
    if isinstance(r, dict):
        for key in ("data", "bytes", "values", "hex"):
            if key in r:
                v = r[key]
                if isinstance(v, str):
                    return bytes.fromhex(v.replace(" ", ""))
                if v and isinstance(v[0], str):
                    return bytes(int(x, 16) for x in v)
                return bytes(v)
    raise RuntimeError("unexpected read_memory result: %r" % (r,))


def type_text(text, timeout=10.0):
    text = text.replace("\\r", "\r").replace("\\n", "\r")
    serial_write(text.encode("latin-1"), timeout)


def serial_write(data, timeout=10.0):
    """Hand bytes to BASIC as serial input (any byte values): put them in the
    driver's receive ring buffer as its UART interrupt would, waiting while
    it is full.  Unlike a real sender this cannot collide with BASIC's own
    output on the half duplex wire."""
    rxhead, rxtail = symbol("RxHead"), symbol("RxTail")
    t0 = time.time()
    while data:
        head, tail = read_mem(rxhead, 1)[0], read_mem(rxtail, 1)[0]
        n = min(len(data), (tail - head - 1) & 0xFF, 0x100 - head)
        if n == 0:
            if time.time() - t0 > timeout:
                raise RuntimeError("serial input not consumed (is BASIC waiting for input?)")
            time.sleep(0.02)
            continue
        write_bytes(RXBUF + head, data[:n])
        write_bytes(rxhead, [(head + n) & 0xFF])
        data, t0 = data[n:], time.time()


def debug_log(start=None):
    args = {}
    if start is not None:
        args["start"] = start
    r = call("get_trace_log", args)
    return r


TRACE = {"enabled": True, "debug_output": True, "output": "memory", "memory_size": "1M"}
TX_RE = re.compile(r"\[UART\] TX START Data:\$([0-9A-F]{2})")


def trace_since(start):
    """All trace lines from sequence start on, and the next sequence."""
    lines = []
    while True:
        r = call("get_trace_log", {"start": start, "count": 1000})
        lines += r.get("lines", [])
        nxt = r.get("next_sequence", start)
        if nxt == start or not r.get("lines"):
            return lines, nxt
        start = nxt


def save_tape(path, timeout=60.0):
    """SAVE in the emulator: the bytes BASIC transmits are taken from the
    UART trace (the emulated wire), cut to the tape and written to path."""
    call("set_trace_log", dict(TRACE, filters=["debug.messages", "mikey.uart.transfers"]))
    start = call("get_trace_log", {"count": 1}).get("next_sequence", 0)
    type_text("SAVE\r")
    data, t0 = bytearray(), time.time()
    try:
        while time.time() - t0 < timeout:
            time.sleep(0.5)
            lines, start = trace_since(start)
            data += bytes(int(m.group(1), 16) for m in map(TX_RE.search, lines) if m)
            span = find_tape(bytes(data))
            if span:
                tape = bytes(data[span[0]:span[1]])
                open(path, "wb").write(tape)
                print("saved %s: %s" % (path, tape_info(tape)))
                return
        raise SystemExit("no complete tape within %d s" % timeout)
    finally:
        call("set_trace_log", dict(TRACE, filters=["debug.messages"]))


def load_tape(path):
    """LOAD in the emulator: the tape goes in as serial input."""
    tape = open(path, "rb").read()
    if find_tape(tape) != (0, len(tape)):
        raise SystemExit("%s is not a complete tape" % path)
    type_text("LOAD\r")
    serial_write(tape, timeout=30.0)
    print("sent %s: %s" % (path, tape_info(tape)))


def boot(rom, bios=None):
    bios = bios or os.path.join(ROOT, "LYNXBOOT.IMG")
    print(call("load_bios", {"file_path": os.path.abspath(bios)}))
    print(call("load_media", {"file_path": os.path.abspath(rom)}))
    call("set_trace_log", {"enabled": True, "filters": ["debug.messages"], "debug_output": True,
                           "output": "memory", "memory_size": "100K"})
    print(call("debug_continue"))


def terminal(rom=None):
    """Interactive session: a thread polls the debug output, the main thread
    reads lines from the keyboard and sends them as serial input."""
    if rom:
        boot(rom)
        print("[booting, waiting for the sign-on...]")
    else:
        call("set_trace_log", {"enabled": True, "filters": ["debug.messages"],
                               "debug_output": True, "output": "memory", "memory_size": "100K"})
    seq = {"next": debug_log().get("next_sequence", 0) if not rom else 0}
    stop = threading.Event()
    lock = threading.Lock()

    def poll():
        while not stop.is_set():
            try:
                with lock:
                    r = debug_log(seq["next"])
                for ln in r.get("lines", []):
                    # strip "@cycles +delta [DEBUG] " prefix
                    i = ln.find("[DEBUG] ")
                    print(ln[i + 8:] if i >= 0 else ln)
                seq["next"] = r.get("next_sequence", seq["next"])
            except Exception as e:      # emulator paused/gone: keep trying
                print("[%s]" % e)
            time.sleep(0.15)

    threading.Thread(target=poll, daemon=True).start()
    print("[terminal: type BASIC lines; Ctrl-C sends BREAK to BASIC; /quit exits, /screen FILE saves the LCD]")
    while True:
        try:
            line = input()
        except KeyboardInterrupt:
            print("^C")
            with lock:
                type_text("\x03")
            continue
        except EOFError:
            break
        if line.strip() == "/quit":
            break
        if line.startswith("/screen"):
            name = (line.split(None, 1) + ["lcd.png"])[1]
            with lock:
                r = call("get_screenshot")
                if isinstance(r, list):
                    r = [c for c in r if isinstance(c, dict) and c.get("type") == "image"][0]
            open(name, "wb").write(base64.b64decode(r["data"]))
            print("[wrote %s]" % name)
            continue
        with lock:
            try:
                type_text(line + "\r")
            except RuntimeError as e:
                print("[%s]" % e)
    stop.set()


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    init()
    cmd = sys.argv[1]
    if cmd == "tools":
        res = rpc("tools/list")
        for t in res["tools"]:
            print(t["name"])
    elif cmd == "call":
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(call(sys.argv[2], args), indent=1)[:4000])
    elif cmd == "boot":
        boot(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    elif cmd == "type":
        type_text(sys.argv[2])
    elif cmd == "log":
        r = debug_log(int(sys.argv[2]) if len(sys.argv) > 2 else None)
        print(json.dumps(r, indent=1)[:6000])
    elif cmd == "screen":
        r = call("get_screenshot")
        if isinstance(r, list):
            r = [c for c in r if isinstance(c, dict) and c.get("type") == "image"][0]
        open(sys.argv[2], "wb").write(base64.b64decode(r["data"]))
        print("wrote", sys.argv[2])
    elif cmd == "save":
        save_tape(sys.argv[2])
    elif cmd == "load":
        load_tape(sys.argv[2])
    elif cmd == "terminal":
        terminal(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "session":
        boot(sys.argv[2])
        time.sleep(4)
        for line in open(sys.argv[3]):
            type_text(line.rstrip("\n") + "\r")
            time.sleep(0.5)
        time.sleep(2)
        r = debug_log(0)
        for ln in r.get("lines", []):
            print(ln)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
