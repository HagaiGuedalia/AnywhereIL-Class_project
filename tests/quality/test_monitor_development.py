import json
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import MagicMock,patch
from urllib.error import URLError
import monitor_development as monitor


class MonitorTests(unittest.TestCase):
    def test_probe_bounds_and_never_returns_private_response_or_exception(self):
        for url in ('https://example.test/api/health','http://localhost/private','http://secret@localhost/api/health','http://localhost/api/health?token=secret'):
            with self.assertRaises(ValueError):monitor.probe(url)
        with patch.object(monitor.request,'build_opener') as build:
            response=MagicMock();response.status=200;response.read.return_value=b'{"status":"ok","mode":"development","secret":"not returned"}'
            build.return_value.open.return_value.__enter__.return_value=response
            result=monitor.probe('http://localhost:3001/api/health')
            self.assertTrue(result['healthy']);self.assertNotIn('secret',json.dumps(result))
            response.read.assert_called_once_with(4097)
            self.assertEqual(build.return_value.open.call_args.kwargs['timeout'],3)
        with patch.object(monitor.request,'build_opener') as build:
            build.return_value.open.side_effect=URLError('sensitive diagnostic')
            result=monitor.probe('http://localhost/api/health')
            self.assertFalse(result['healthy']);self.assertNotIn('sensitive',json.dumps(result))

    def test_file_state_deduplicates_failure_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'state.json'
            good={'healthy':True,'at':'2026-12-20T00:00:00Z'};bad={**good,'healthy':False}
            self.assertFalse(monitor.record_transition(good,target)['changed'])
            self.assertTrue(monitor.record_transition(bad,target)['changed'])
            self.assertFalse(monitor.record_transition(bad,target)['changed'])
            self.assertTrue(monitor.record_transition(good,target)['changed'])

    def test_database_alerts_require_demo_and_are_transition_deduplicated(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'monitor.db'
            with closing(sqlite3.connect(target)) as conn:
                conn.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY,role TEXT,disabled INTEGER);INSERT INTO users VALUES(1,'admin',0);CREATE TABLE notifications(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,body TEXT,created_at TEXT,event TEXT,critical INTEGER);CREATE TABLE outbox(id INTEGER PRIMARY KEY,user_id INTEGER,channel TEXT,notification_id INTEGER,delivery TEXT);")
                conn.commit()
            bad={'healthy':False,'at':'2026-12-20T00:00:00Z'}
            with patch.dict(os.environ,{'APP_ENV':'production','DEMO_MODE':'false'}),self.assertRaises(ValueError):monitor.record_transition(bad,'unused',target)
            with patch.dict(os.environ,{'APP_ENV':'development','DEMO_MODE':'true'}):
                self.assertEqual(monitor.record_transition(bad,'unused',target)['queued_simulated_alerts'],1)
                self.assertEqual(monitor.record_transition(bad,'unused',target)['queued_simulated_alerts'],0)
                self.assertEqual(monitor.record_transition({**bad,'healthy':True},'unused',target)['queued_simulated_alerts'],1)
            with closing(sqlite3.connect(target)) as conn:
                self.assertEqual(conn.execute('SELECT count(*) FROM notifications').fetchone()[0],2)
                self.assertEqual(conn.execute("SELECT count(*) FROM outbox WHERE delivery='not_sent_development'").fetchone()[0],2)


if __name__=='__main__':unittest.main()
