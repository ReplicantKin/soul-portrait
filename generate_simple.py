#!/usr/bin/env python3
"""Simple image generation server for Soul Portrait"""
import json, urllib.request, base64, os, time
from http.server import HTTPServer, BaseHTTPRequestHandler

API_KEY = "sk-cp-pFxcbAapG0ZnQUhq1dazvbv3JpW4lH-aOuHvGMb4UvYckJJuPg-m2058k4CLEVamb5C-PfuI2wQGRgdA-ThHshQrUwNs20sspTraTdAF86O6wwm4tr0YS_Q"

os.makedirs("/root/.openclaw/workspace/soul-portrait/generated", exist_ok=True)

def generate_image(prompt, request_id):
    data = json.dumps({
        "model": "image-01",
        "prompt": prompt,
        "aspect_ratio": "1:1",
        "response_format": "base64"
    }).encode('utf-8')
    
    req = urllib.request.Request(
        "https://api.minimax.chat/v1/image_generation",
        data=data,
        headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {API_KEY}'},
        method='POST'
    )
    
    with urllib.request.urlopen(req, timeout=180) as response:
        result = json.loads(response.read().decode('utf-8'))
        # Correct structure: result['data']['image_base64']
        b64_data = result.get('data', {}).get('image_base64', [])
        if b64_data and len(b64_data) > 0:
            img_data = base64.b64decode(b64_data[0])
            img_path = f"/root/.openclaw/workspace/soul-portrait/generated/{request_id}.jpg"
            with open(img_path, 'wb') as f:
                f.write(img_data)
            return {'status': 'success', 'image_id': request_id}
    return {'status': 'error', 'error': 'No image data'}

class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
    
    def do_GET(self):
        if self.path == '/health':
            self.send_json({'status': 'ok'})
        elif self.path.startswith('/image/'):
            request_id = self.path.split('/')[-1]
            img_path = f"/root/.openclaw/workspace/soul-portrait/generated/{request_id}.jpg"
            if os.path.exists(img_path):
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Access-Control-Allow-Origin', '*')
                with open(img_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_json({'error': 'Not found'}, 404)
    
    def do_POST(self):
        if self.path == '/generate-image':
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)
                data = json.loads(body)
                prompt = data.get('prompt', '')
                if not prompt:
                    return self.send_json({'error': 'No prompt'}, 400)
                request_id = str(int(time.time() * 1000))
                result = generate_image(prompt, request_id)
                self.send_json(result)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.send_json({'error': str(e)}, 500)
        else:
            self.send_json({'error': 'Not found'}, 404)
    
    def log_message(self, format, *args):
        print(f"{format % args}")

if __name__ == '__main__':
    server = HTTPServer(('0.0.0.0', 8081), Handler)
    print('Server running on port 8081')
    server.serve_forever()
