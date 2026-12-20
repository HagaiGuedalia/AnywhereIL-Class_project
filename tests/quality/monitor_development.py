"""Bounded local health monitoring; optional deduplicated simulated admin alerts."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import time
from urllib import request, error, parse

MAX_BODY=4096


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def probe(url,timeout=3):
    target=parse.urlsplit(url)
    if (target.scheme!='http' or target.hostname not in ('localhost','127.0.0.1','fullfrontend','fullbackend')
            or target.username or target.password or target.query or target.fragment
            or target.path not in ('/health','/api/health') or not .2<=timeout<=10):
        raise ValueError('A bounded local development health endpoint is required')
    started=time.perf_counter()
    result={'at':datetime.now(timezone.utc).isoformat(),'healthy':False,'status_code':None,'code':'unavailable'}
    try:
        opener=request.build_opener(request.ProxyHandler({}),_NoRedirect())
        with opener.open(url,timeout=timeout) as response:
            result['status_code']=response.status
            raw=response.read(MAX_BODY+1)
        if len(raw)>MAX_BODY:
            result['code']='invalid_response'
        else:
            body=json.loads(raw)
            result['healthy']=result['status_code']==200 and isinstance(body,dict) and body.get('status')=='ok' and body.get('mode')=='development'
            result['code']='ok' if result['healthy'] else 'invalid_response'
    except error.HTTPError as exc:
        result.update(status_code=exc.code,code='http_error')
    except (error.URLError,TimeoutError,OSError):
        result['code']='unavailable'
    except (ValueError,TypeError):
        result['code']='invalid_response'
    result['elapsed_ms']=round((time.perf_counter()-started)*1000,2)
    return result


def record_transition(result,state_file,db_path=None):
    """Persist transitions atomically. First healthy sample is not an alert."""
    healthy=bool(result['healthy'])
    if db_path is None:
        target=Path(state_file)
        try:
            old=json.loads(target.read_text(encoding='utf-8')).get('healthy')
        except (OSError,ValueError,AttributeError):
            old=None
        changed=(old is False and healthy) or (not healthy and old is not False)
        target.parent.mkdir(parents=True,exist_ok=True)
        temporary=target.with_name(target.name+'.tmp')
        temporary.write_text(json.dumps({'healthy':healthy,'at':result['at']}),encoding='utf-8')
        temporary.replace(target)
        return {'changed':changed,'queued_simulated_alerts':0}
    if os.getenv('APP_ENV')!='development' or os.getenv('DEMO_MODE','').lower()!='true':
        raise ValueError('Database alerts require explicit development and demo mode')
    # Existing local DB only. All transitions/notifications share one write lock,
    # so independent scheduler processes do not enqueue duplicate alerts.
    with closing(sqlite3.connect(Path(db_path).resolve().as_uri()+'?mode=rw',uri=True,timeout=3,isolation_level=None)) as conn:
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('BEGIN IMMEDIATE')
        try:
            conn.execute('CREATE TABLE IF NOT EXISTS monitor_state(id INTEGER PRIMARY KEY CHECK(id=1),healthy INTEGER NOT NULL,at TEXT NOT NULL)')
            row=conn.execute('SELECT healthy FROM monitor_state WHERE id=1').fetchone()
            old=None if row is None else bool(row[0])
            changed=(old is False and healthy) or (not healthy and old is not False)
            queued=0
            if changed:
                event='operational_recovered' if healthy else 'operational_unhealthy'
                title='בדיקת זמינות: השירות חזר לפעול' if healthy else 'בדיקת זמינות: השירות אינו זמין'
                body='ניטור פיתוח מקומי זיהה שינוי בזמינות. התראה זו נשמרת במערכת ובתור הדמיה; לא נשלחה הודעה חיצונית.'
                for (user_id,) in conn.execute("SELECT id FROM users WHERE role='admin' AND disabled=0").fetchall():
                    notification=conn.execute('INSERT INTO notifications(user_id,title,body,created_at,event,critical) VALUES(?,?,?,?,?,1)',
                                              (user_id,title,body,result['at'],event)).lastrowid
                    conn.execute("INSERT INTO outbox(user_id,channel,notification_id,delivery) VALUES(?,'email',?,'not_sent_development')",(user_id,notification))
                    queued+=1
            conn.execute('INSERT INTO monitor_state(id,healthy,at) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET healthy=excluded.healthy,at=excluded.at',
                         (int(healthy),result['at']))
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    return {'changed':changed,'queued_simulated_alerts':queued}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',default='http://127.0.0.1:3001/api/health')
    parser.add_argument('--state-file',default='artifacts/monitor-state.json')
    parser.add_argument('--database')
    parser.add_argument('--iterations',type=int,default=1)
    parser.add_argument('--interval',type=int,default=60)
    args=parser.parse_args()
    if not 1<=args.iterations<=1440 or not 10<=args.interval<=240:
        parser.error('Bounded iterations1..1440 and interval10..240 seconds required')
    final=None
    for index in range(args.iterations):
        try:
            final=probe(args.url)
            final.update(record_transition(final,args.state_file,args.database))
        except (ValueError,OSError,sqlite3.Error):
            final={'at':datetime.now(timezone.utc).isoformat(),'healthy':False,'code':'monitor_configuration_or_state_error'}
        print(json.dumps(final),flush=True)  # No URL, response body, credentials or exception details.
        if index+1<args.iterations:time.sleep(args.interval)
    raise SystemExit(0 if final and final['healthy'] else 1)
