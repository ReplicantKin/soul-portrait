#!/usr/bin/env python3
"""
Soul Portrait Image Generation Server
Uses MiniMax API for image generation with base64 response
"""

import json
import urllib.request
import urllib.error
import base64
import uuid
import time
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs

MINIMAX_API_KEY = "sk-cp-pFxcbAapG0ZnQUhq1dazvbv3JpW4lH-aOuHvGMb4UvYckJJuPg-m2058k4CLEVamb5C-PfuI2wQGRgdA-ThHshQrUwNs20sspTraTdAF86O6wwm4tr0YS_Q"
MINIMAX_API_URL = "https://api.minimax.chat/v1/image_generation"

class ImageGenerator:
    def __init__(self):
        self.results = {}
        self.lock = None  # Will be set later
    
    def generate(self, prompt: str, request_id: str) -> dict:
        try:
            data = json.dumps({
                "model": "image-01",
                "prompt": prompt,
                "aspect_ratio": "1:1",
                "response_format": "base64"
            }).encode('utf-8')
            
            req = urllib.request.Request(
                MINIMAX_API_URL,
                data=data,
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {MINIMAX_API_KEY}'
                },
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=180) as response:
                result = json.loads(response.read().decode('utf-8'))
                
                if 'data' in result and len(result['data']) > 0:
                    image_base64 = result['data'][0].get('b64_image', '')
                    if image_base64:
                        # Save to file
                        img_data = base64.b64decode(image_base64)
                        img_path = f"/root/.openclaw/workspace/soul-portrait/generated/{request_id}.jpg"
                        os.makedirs(os.path.dirname(img_path), exist_ok=True)
                        with open(img_path, 'wb') as f:
                            f.write(img_data)
                        self.results[request_id] = {
                            'status': 'success',
                            'image_path': img_path
                        }
                    else:
                        self.results[request_id] = {
                            'status': 'error',
                            'error': 'No image data returned'
                        }
                else:
                    self.results[request_id] = {
                        'status': 'error',
                        'error': 'No image in response'
                    }
                    
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else str(e)
            self.results[request_id] = {
                'status': 'error',
                'error': f'HTTP {e.code}: {error_body[:500]}'
            }
        except Exception as e:
            self.results[request_id] = {
                'status': 'error',
                'error': str(e)
            }

generator = ImageGenerator()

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
                self.end_headers()
                with open(img_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.send_header('Content-Type', 'text/plain')
                self.end_headers()
                self.wfile.write(b'Image not found')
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
                    return self.send_json({'error': 'No prompt provided'}, 400)
                
                request_id = str(int(time.time() * 1000))
                
                # Generate in background
                import threading
                thread = threading.Thread(target=generator.generate, args=(prompt, request_id))
                thread.start()
                
                self.send_json({'request_id': request_id, 'status': 'processing'})
                
            except Exception as e:
                self.send_json({'error': str(e)}, 500)
                
        elif self.path.startswith('/result/'):
            request_id = self.path.split('/')[-1]
            if request_id in generator.results:
                result = generator.results.pop(request_id)
                self.send_json(result)
            else:
                self.send_json({'status': 'processing'}, 202)
        else:
            self.send_json({'error': 'Not found'}, 404)
    
    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")

if __name__ == '__main__':
    import threading
    generator.lock = threading.Lock()
    
    server = HTTPServer(('0.0.0.0', 8081), Handler)
    print('Soul Portrait Image Server running on http://0.0.0.0:8081')
    server.serve_forever()
