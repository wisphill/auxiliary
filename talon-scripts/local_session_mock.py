"""Loopback-only functional fixture for k6."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def start(rows):
    ids={r['seller']:r['ids'] for r in rows}
    seen=set()
    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*args):
            pass
        def do_PUT(self):
            m=re.fullmatch(r'/v2/customer_sessions/(phil-test-session-[A-Za-z0-9_-]{24})\?dry=(true|false)',self.path)
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            session=payload['customerSession']
            sellers=[x['attributes']['sellerId'] for x in session['cartItems']]
            if (not m or m[1] in seen or len(set(sellers))!=len(sellers)
                    or session['state']!=('open' if m[2]=='true' else 'closed')
                    or not payload['runRuleEngine'] or self.headers.get('Authorization')!='ApiKey-v1 local'):
                return self.send_error(400)
            seen.add(m[1])
            session.update(applicationId=34,integrationId=m[1])
            effects=[dict(campaignId=ids[s][0],effectType='setDiscountPerItem') for s in sellers]
            body=json.dumps(dict(customerSession=session,effects=effects)).encode()
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server.server_port
