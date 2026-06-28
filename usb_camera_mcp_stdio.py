#!/usr/bin/env python3
import sys
import json
import cv2
import tempfile
import base64
import requests
import subprocess


def get_wsl_ip():
    """WSLのIPアドレスを自動取得"""
    try:
        result = subprocess.run(
            ["wsl", "-d", "Ubuntu-24.04", "hostname", "-I"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip().split()[0]
    except Exception as e:
        return None


def list_cameras():
    cameras = []
    for i in range(5):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            cameras.append({"id": i, "name": f"Camera {i}"})
            cap.release()
    return {"cameras": cameras}


def capture_image(camera_id=0, save_path=None):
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
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            cv2.imwrite(f.name, frame)
            return {"path": f.name}


def analyze_camera_image(
    camera_id=0,
    wsl_ip=None,
    prompt="この画像に何が写っていますか？詳細に説明してください。",
):
    # 画像キャプチャ
    cap = cv2.VideoCapture(camera_id)
    if not cap.isOpened():
        return {"error": f"Camera {camera_id} not found"}
    ret, frame = cap.read()
    cap.release()
    if not ret:
        return {"error": "Failed to capture image"}

    # 画像をbase64エンコード
    _, buffer = cv2.imencode(".jpg", frame)
    img_base64 = base64.b64encode(buffer.tobytes()).decode("utf-8")

    # WSLのIPを取得（省略時は自動取得）
    if wsl_ip is None:
        wsl_ip = get_wsl_ip()
        if not wsl_ip:
            return {
                "error": "WSL IPが取得できません。wsl_ipを指定するか、WSLを起動してください。"
            }

    # Ollama APIにリクエスト
    url = f"http://{wsl_ip}:11434/api/generate"
    payload = {
        "model": "qwen2.5-vl-3b",
        "prompt": prompt,
        "images": [img_base64],
        "stream": False,
    }

    try:
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        return {"analysis": result.get("response", "VLMからの応答がありません")}
    except Exception as e:
        return {"error": f"VLM解析に失敗しました: {str(e)}"}


def handle_request(request):
    method = request.get("method")
    params = request.get("params", {})
    req_id = request.get("id")

    # MCP プロトコルの初期化ハンドシェイク
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2025-11-25",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "usb-camera", "version": "1.0.0"},
            },
        }

    # 通知メッセージ（レスポンス不要）
    if method and method.startswith("notifications/"):
        return None

    if method == "tools/list":
        tools = [
            {
                "name": "list_cameras",
                "description": "利用可能なUSBカメラを一覧表示",
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "capture_image",
                "description": "USBカメラから画像をキャプチャして保存",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "camera_id": {"type": "integer", "default": 0},
                        "save_path": {"type": "string"},
                    },
                    "required": [],
                },
            },
            {
                "name": "analyze_camera_image",
                "description": "USBカメラから画像をキャプチャし、VLMで解析",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "camera_id": {"type": "integer", "default": 0},
                        "wsl_ip": {
                            "type": "string",
                            "description": "WSLのIP（省略時は自動取得）",
                        },
                        "prompt": {
                            "type": "string",
                            "default": "この画像に何が写っていますか？詳細に説明してください。",
                        },
                    },
                    "required": [],
                },
            },
        ]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": tools},
        }

    if method == "tools/call":
        tool_name = params.get("name")
        args = params.get("arguments", {})
        if tool_name == "list_cameras":
            tool_result = list_cameras()
        elif tool_name == "capture_image":
            tool_result = capture_image(**args)
        elif tool_name == "analyze_camera_image":
            tool_result = analyze_camera_image(**args)
        else:
            tool_result = {"error": "Tool not found"}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(tool_result, ensure_ascii=False)}]
            },
        }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": "Method not found"},
    }


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle_request(request)
            if response is not None:
                print(json.dumps(response), flush=True)
        except Exception as e:
            error_resp = {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": str(e)},
                "id": None,
            }
            print(json.dumps(error_resp), flush=True)


if __name__ == "__main__":
    main()
