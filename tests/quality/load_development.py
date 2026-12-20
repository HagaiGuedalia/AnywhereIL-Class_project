"""Strict, local-only 200-user authenticated read load probe; no third-party packages."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from http.cookiejar import CookieJar
import json
from pathlib import Path
import re
import statistics
import threading
import time
from urllib import request, error, parse
import uuid


def client(base):
    opener = request.build_opener(request.HTTPCookieProcessor(CookieJar()))
    def call(path, data=None):
        call.server_ms=None
        req = request.Request(base + path, data=None if data is None else json.dumps(data).encode(),
                              headers={'Content-Type':'application/json', 'X-Requested-With':'AnywhereIL'},
                              method='GET' if data is None else 'POST')
        with opener.open(req, timeout=30) as response:
            server_timing=re.search(r"app;dur=([\d.]+)",response.headers.get('Server-Timing',''))
            call.server_ms=float(server_timing[1]) if server_timing else None
            return response.status, json.loads(response.read(1000000))
    call.server_ms=None
    return call


def run(base, users):
    parsed = parse.urlparse(base)
    if parsed.scheme != 'http' or parsed.hostname not in ('localhost','127.0.0.1','fullfrontend','fullbackend'):
        raise ValueError('This synthetic load probe permits local development hosts only')
    _, config = client(base)('/api/config')
    if config.get('development') is not True or config.get('demo') is not True:
        raise ValueError('Explicit development DEMO_MODE=true environment required')
    run_id = uuid.uuid4().hex[:12]
    def prepare(index):
        call = client(base)
        status, _ = call('/api/auth/register', {'email':f'load-{run_id}-{index}@example.test',
            'password':'SyntheticLoad-2026!', 'role':'guest', 'full_name':'Synthetic load participant',
            'phone':'0500000000', 'institution_id':1, 'city':'ירושלים', 'privacy_consent':True})
        if status != 201: raise RuntimeError('Synthetic account setup failed')
        return call
    # Password hashing/setup is deliberately outside the measured read workload.
    with ThreadPoolExecutor(max_workers=4) as pool:
        clients = list(pool.map(prepare, range(users)))
    gate = threading.Barrier(users)
    def sample(call):
        gate.wait(timeout=60)
        results = []
        for path in ('/api/profile','/api/requests'):
            started = time.perf_counter()
            try:
                status, _ = call(path)
            except (error.URLError, OSError, ValueError):
                status = 0
            results.append({'path':path,'ms':round((time.perf_counter()-started)*1000,2),'status':status,'server_ms':call.server_ms})
        return results
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=users) as pool:
        samples = [row for batch in pool.map(sample,clients) for row in batch]
    latency = sorted(row['ms'] for row in samples)
    server_latency=sorted(row['server_ms'] for row in samples if row['server_ms'] is not None)
    fast = sum(row['status']==200 and row['ms']<500 for row in samples)
    report = {'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'environment':'local development; no network throttling',
        'virtual_users':users, 'distinct_authenticated_accounts':users, 'samples':len(samples),
        'workload':'each user GET /api/profile then GET /api/requests; account registration excluded',
        'p50_ms':statistics.median(latency), 'p95_ms':latency[max(0,__import__('math').ceil(len(latency)*.95)-1)],
        'server_p50_ms':statistics.median(server_latency) if server_latency else None,
        'server_p95_ms':server_latency[max(0,__import__('math').ceil(len(server_latency)*.95)-1)] if server_latency else None,
        'successful_responses':sum(row['status']==200 for row in samples),
        'under_500ms_and_success_percent':round(fast/len(samples)*100,2),
        'elapsed_seconds':round(time.perf_counter()-started,2),
        'passed':fast/len(samples)>=.95, 'limitations':'Read workload only; not 4G, production, sustained soak or auth/write performance.'}
    return report


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base-url',default='http://127.0.0.1:3001')
    parser.add_argument('--users',type=int,default=200)
    parser.add_argument('--output',default='artifacts/full-load.json')
    args=parser.parse_args()
    if not 2<=args.users<=200: parser.error('users must be between 2 and 200')
    result=run(args.base_url.rstrip('/'),args.users)
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['passed'] else 1)
