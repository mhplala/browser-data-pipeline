#!/usr/bin/env python3
"""
HTTP Bridge Server — 将浏览器中的数据传输到本地文件系统
=====================================================
用途: 浏览器 JS 无法直接写文件，通过本地 HTTP 服务器接收 POST 数据并保存

使用方法:
    # 启动服务器 (后台运行)
    python3 http-bridge-server.py --port 18234 --output /tmp/data.json &

    # 在浏览器 console 中发送数据:
    fetch('http://localhost:18234/save', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: localStorage.getItem('my_data')
    }).then(r => r.json()).then(d => console.log('Saved:', d));

    # 服务器收到数据后自动保存并退出
"""

import argparse
import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler


class BridgeHandler(BaseHTTPRequestHandler):
    """处理跨域 POST 请求，保存 JSON 数据到文件"""

    output_path = "/tmp/bridge_data.json"
    auto_shutdown = True

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        """处理 CORS 预检请求"""
        self.send_response(200)
        self._cors_headers()
        self.end_headers()

    def do_POST(self):
        """接收 JSON 数据并保存到文件"""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            # 验证 JSON 格式
            data = json.loads(body)
            record_count = len(data) if isinstance(data, list) else 1

            # 确保输出目录存在
            os.makedirs(os.path.dirname(self.output_path) or ".", exist_ok=True)

            # 保存到文件
            with open(self.output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            file_size = os.path.getsize(self.output_path)
            result = {
                "status": "ok",
                "records": record_count,
                "bytes": file_size,
                "path": self.output_path,
            }
            print(f"[+] Saved {record_count} records ({file_size:,} bytes) → {self.output_path}")

            self.send_response(200)
            self._cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())

            # 自动关闭服务器
            if self.auto_shutdown:
                print("[+] Data received, shutting down server...")
                import threading
                threading.Thread(target=self.server.shutdown).start()

        except json.JSONDecodeError as e:
            self.send_response(400)
            self._cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": f"Invalid JSON: {e}"}).encode())

    def log_message(self, format, *args):
        """静默 HTTP 日志"""
        pass


def main():
    parser = argparse.ArgumentParser(description="HTTP Bridge Server for browser → filesystem data transfer")
    parser.add_argument("--port", type=int, default=18234, help="Server port (default: 18234)")
    parser.add_argument("--output", "-o", default="/tmp/bridge_data.json", help="Output file path")
    parser.add_argument("--no-auto-shutdown", action="store_true", help="Don't auto-shutdown after receiving data")
    args = parser.parse_args()

    BridgeHandler.output_path = args.output
    BridgeHandler.auto_shutdown = not args.no_auto_shutdown

    server = HTTPServer(("127.0.0.1", args.port), BridgeHandler)
    print(f"[+] HTTP Bridge Server listening on http://localhost:{args.port}")
    print(f"[+] Output path: {args.output}")
    print(f"[+] Auto-shutdown: {'yes' if BridgeHandler.auto_shutdown else 'no'}")
    print(f"\n[*] Waiting for POST to http://localhost:{args.port}/save ...")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Server stopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
