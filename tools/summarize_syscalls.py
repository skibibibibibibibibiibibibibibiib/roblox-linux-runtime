"""Summarize selected Wine syscall trace records without exposing pointer data."""
import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import re


CALL_RE = re.compile(
    r"^([0-9a-f]{4}):SysCall\s+([A-Za-z0-9_]+)\(([^)]*)\)", re.IGNORECASE
)
RET_RE = re.compile(
    r"^([0-9a-f]{4}):SysRet\s+([A-Za-z0-9_]+)\(\)\s+retval=([0-9a-f]+)",
    re.IGNORECASE,
)
SAFE_APIS = {"NtQuerySystemInformation", "NtRaiseHardError", "NtTerminateProcess"}
CURRENT_PROCESS_HANDLES = {"ffffffffffffffff", "ffffffff"}


def _hex(value):
    return f"0x{int(value, 16):08x}"


def summarize(text, thread=None):
    """Return a pointer-free event summary, selecting the thread querying class 0x4d."""
    explicit_thread = thread is not None
    records = []
    candidate_threads = []
    pending = defaultdict(deque)
    for line_number, line in enumerate(text.splitlines(), start=1):
        call = CALL_RE.match(line)
        if call:
            call_thread, api, arguments = call.groups()
            api_key = api.lower()
            if api_key not in {name.lower() for name in SAFE_APIS}:
                continue
            args = [arg.strip().lower() for arg in arguments.split(",")]
            event = {"line": line_number, "api": api}
            if api_key == "ntquerysysteminformation" and args:
                if not re.fullmatch(r"[0-9a-f]{1,8}", args[0]):
                    continue
                event["system_information_class"] = _hex(args[0])
                if int(args[0], 16) == 0x4D and call_thread not in candidate_threads:
                    candidate_threads.append(call_thread)
            elif api_key == "ntterminateprocess" and len(args) >= 2:
                if args[0] in CURRENT_PROCESS_HANDLES and re.fullmatch(r"[0-9a-f]{1,8}", args[1]):
                    event["requested_exit_status"] = _hex(args[1])
            record = {"thread": call_thread, "event": event}
            records.append(record)
            pending[(call_thread, api_key)].append(record)
            continue

        ret = RET_RE.match(line)
        if not ret:
            continue
        return_thread, api, status = ret.groups()
        queue = pending.get((return_thread, api.lower()))
        if queue:
            queue.popleft()["event"]["return_status"] = _hex(status)

    if thread is None:
        if not candidate_threads:
            raise ValueError("trace has no NtQuerySystemInformation(class 0x4d) thread; use --thread")
        thread = candidate_threads[0]
    thread = thread.lower()
    events = [record["event"] for record in records if record["thread"].lower() == thread]
    if not events:
        raise ValueError(f"thread {thread} has no supported syscall records")
    return {
        "target_thread": thread,
        "thread_selection": "explicit" if explicit_thread
        else "first NtQuerySystemInformation class 0x4d",
        "events": events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="Wine +syscall trace log")
    parser.add_argument("--thread", help="select a Wine thread ID instead of class 0x4d discovery")
    args = parser.parse_args()
    try:
        result = summarize(args.log.read_text(errors="replace"), args.thread)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
