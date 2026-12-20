"""Two actual ASGI processes share an isolated temporary SQLite store."""
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib import request,error
import uuid


def _port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]


def _client():
    opener=request.build_opener(request.ProxyHandler({}),request.HTTPCookieProcessor(CookieJar()))
    def call(port,path,method='GET',data=None):
        req=request.Request(f'http://127.0.0.1:{port}'+path,method=method,
            data=None if data is None else json.dumps(data).encode(),
            headers={'Content-Type':'application/json','X-Requested-With':'AnywhereIL'})
        try:
            with opener.open(req,timeout=5) as response:return response.status,json.loads(response.read(65536))
        except error.HTTPError as exc:
            with exc:return exc.code,json.loads(exc.read(65536))
    return call


class CrossProcessRevocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory()
        cls.processes=[]
        cls.ports=[]
        configured=os.getenv('QUALITY_BACKEND_DIR')
        backend=Path(configured) if configured else Path(__file__).resolve().parents[2]/'backend'
        env={'APP_ENV':'development','DEMO_MODE':'true','AI_PROVIDER':'local_model','APP_DB_THREADS':'4',
             'APP_DB_PATH':str(Path(cls.temporary.name)/'isolated.sqlite3'),'PYTHONUNBUFFERED':'1',
             'PYTHONPATH':str(backend),'GOOGLE_AUTH_ENABLED':'false'}
        # Minimal platform settings, deliberately excluding all external credentials.
        for key in ('PATH','SystemRoot','SYSTEMROOT'):
            if key in os.environ:env[key]=os.environ[key]
        try:
            for _ in range(2):
                port=_port()
                process=subprocess.Popen([sys.executable,'-m','uvicorn','full_main:app','--host','127.0.0.1',
                    '--port',str(port),'--no-access-log','--log-level','error'],cwd=backend,env=env,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                cls.processes.append(process);cls.ports.append(port)
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    try:
                        if _client()(port,'/api/health')[0]==200:break
                    except (error.URLError,OSError):pass
                    if process.poll() is not None:raise RuntimeError('Isolated ASGI process failed to start')
                    time.sleep(.1)
                else:raise RuntimeError('Isolated ASGI process health timeout')
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for process in cls.processes:
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
        cls.temporary.cleanup()

    def test_disable_logout_and_account_deletion_revoke_in_both_processes(self):
        first,second=self.ports
        self.assertNotEqual(self.processes[0].pid,self.processes[1].pid)
        admin=_client();guest=_client()
        self.assertEqual(admin(first,'/api/auth/login','POST',{'email':'admin@example.test','password':'DemoOnly-2026!'})[0],200)
        email=f'process-{uuid.uuid4().hex}@example.test';password='SyntheticProcess-2026!'
        status,body=guest(first,'/api/auth/register','POST',{'email':email,'password':password,'role':'guest',
            'full_name':'Synthetic process participant','phone':'0500000000','institution_id':1,'privacy_consent':True})
        self.assertEqual(status,201);user_id=body['user']['id']
        for port in self.ports:self.assertEqual(guest(port,'/api/auth/me')[0],200)
        self.assertEqual(admin(first,f'/api/admin/users/{user_id}','PATCH',{'disabled':True})[0],200)
        for port in self.ports:self.assertEqual(guest(port,'/api/auth/me')[0],401)
        self.assertEqual(admin(second,f'/api/admin/users/{user_id}','PATCH',{'disabled':False})[0],200)
        for port in self.ports:self.assertEqual(guest(port,'/api/auth/me')[0],401) # revoked session never resurrects
        self.assertEqual(guest(first,'/api/auth/login','POST',{'email':email,'password':password})[0],200)
        self.assertEqual(guest(second,'/api/auth/me')[0],200)
        self.assertEqual(guest(second,'/api/auth/logout','POST')[0],200)
        for port in self.ports:self.assertEqual(guest(port,'/api/auth/me')[0],401)
        self.assertEqual(guest(second,'/api/auth/login','POST',{'email':email,'password':password})[0],200)
        self.assertEqual(guest(first,'/api/profile','DELETE',{'password':password})[0],200)
        for port in self.ports:self.assertEqual(guest(port,'/api/auth/me')[0],401)


if __name__=='__main__':unittest.main()
