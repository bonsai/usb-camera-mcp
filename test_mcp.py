#!/usr/bin/env python3
import json
import subprocess

# Test initialize
test_request = {
    "jsonrpc": "2.0",
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {}
    },
    "id": 1
}

proc = subprocess.Popen(
    ["python", "usb_camera_mcp_stdio.py"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True
)

# Send initialize request
stdout, stderr = proc.communicate(json.dumps(test_request) + "\n", timeout=5)

print("STDOUT:")
print(stdout)
print("\nSTDERR:")
print(stderr)

if stdout:
    try:
        response = json.loads(stdout.strip())
        print("\nParsed response:")
        print(json.dumps(response, indent=2))
    except:
        print("(Could not parse response)")
