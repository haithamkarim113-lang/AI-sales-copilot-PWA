"""Unwired runner adapter for a future approved, private n8n transport."""
import json
from urllib.parse import urlsplit
import http.client

def query_for(subject_id, url, header_key):
    target = urlsplit(url)
    if (target.scheme != 'https' or not target.hostname or target.username or target.password
            or target.path != '/webhook/lam3i-private-restore-a' or target.query or target.fragment
            or target.hostname.endswith('n8n.cloud') or len(header_key)<32):
        raise ValueError('private endpoint and binding required')
    def query(subject, message):
        if not subject_id or subject != subject_id:
            raise PermissionError
        conn = http.client.HTTPSConnection(target.hostname,target.port or 443,timeout=42)
        try:
            conn.request('POST',target.path,json.dumps({'message':message}).encode(),
                         {'Content-Type':'application/json','X-Lam3i-Runner':header_key})
            response = conn.getresponse()
            if response.status != 200 or response.headers.get_content_type()!='application/json':
                raise ValueError
            raw = response.read(16385)
            if len(raw)>16384:
                raise ValueError
            payload = json.loads(raw)
            if set(payload) != {'output'} or type(payload['output']) is not str:
                raise ValueError
            return payload['output']
        finally:
            conn.close()
    return query
