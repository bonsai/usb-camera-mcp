#!/usr/bin/env python3
import cv2
import base64
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import tempfile
import os

TOOLS = [
    {
        "name": "capture_image",
        "description": "USBカメラから画像をキャプチャして保存する。オプションでカメラIDを指定可能。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "camera_id": {
                    "type": "integer",
                    "default": 0,
                    "description": "カメラデバイスID",
                },
                "save_path": {
                    "type": "string",
                    "description": "保存先パス（省略時は一時ファイル）",
                },
            },
        },
    },
    {
        "name": "list_cameras",
        "description": "利用可能なカメラデバイスをリストする",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class MCPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/tools/list":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"tools": TOOLS}).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/tools/call":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body)
                tool_name = data.get("name")
                args = data.get("arguments", {})
                if tool_name == "capture_image":
                    result = self.capture_image(args)
                elif tool_name == "list_cameras":
                    result = self.list_cameras()
                else:
                    result = {"error": "Tool not found"}
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(result).encode())
            except Exception as e:
                self.send_error(500, str(e))
        else:
            self.send_error(404)

    def capture_image(self, args):
        camera_id = args.get("camera_id", 0)
        save_path = args.get("save_path")
        cap = cv2.VideoCapture(camera_id)
        if not cap.isOpened():
            return {"error": f"Camera {camera_id} not found"}
        ret, frame = cap.read()
        cap.release()
        if not ret:
            return {"error": "Failed to capture image"}
        if save_path:
            cv2.imwrite(save_path, frame)
            return {"path": save_path}
        else:
            # 一時ファイルに保存
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
                cv2.imwrite(f.name, frame)
                return {"path": f.name}

    def list_cameras(self):
        cameras = []
        for i in range(5):  # 最大5台チェック
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                cameras.append({"id": i, "name": f"Camera {i}"})
                cap.release()
        return {"cameras": cameras}


if __name__ == "__main__":
    server = HTTPServer(("localhost", 8080), MCPRequestHandler)
    print("MCP Server running on http://localhost:8080")
    server.serve_forever()
