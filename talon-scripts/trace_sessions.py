"""Bounded, dry-only HTTP diagnostic for the Test 34 benchmark."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse, random, hashlib, json, os, re, subprocess, tempfile, threading, time, uuid

from talon_campaigns import BASE
from load_sessions import CONF

def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', action='store_true', help='After the control, send up to 10 dry probes at 2/s')
    args=parser.parse_args()
    os.umask(0o077)
    key=(CONF/'integration-key-34').read_text().strip()
    if not re.fullmatch('[a-fA-F0-9]{64}',key):
        raise ValueError('Bad key format')
    d=Path(__file__).resolve().parent/'reports'
    rng=random.Random(34)
    items=[dict(sku=f'PHIL-{n}',name='PhilTest',price=rng.randint(500,1000),quantity=1,
                attributes={'sellerId':f'Seller-PhilTest{n}'}) for n in rng.sample(range(1,1251),10)]
    body=dict(customerSession=dict(state='open',cartItems=items),runRuleEngine=True,
              responseContent=['customerSession'])
    folder=d/('http-trace-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
    folder.mkdir(parents=True)
    print(folder,flush=True)
    (folder/'cart.json').write_text(json.dumps(body,indent=2))
    dest=folder/'http.json'
    stop=threading.Event()
    def probe(i):
        sid='phil-test-session-'+uuid.uuid4().hex
        x=dict(n=i,session=sid,started=now())
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/'cart').write_text(json.dumps(body))
            if i and stop.is_set(): return None
            cmd=['curl','-q','--silent','--verbose','--trace-time','--max-time','20','--config','-','-X','PUT',
                 '-H','Content-Type: application/json','--data-binary','@'+str(p/'cart'),
                 '--output',str(p/'data'),'-w','%{json}',
                 BASE+'/v2/customer_sessions/'+sid+'?dry=true']
            r=subprocess.run(cmd,input='header = "Authorization: ApiKey-v1 '+key+'"\n',capture_output=True,text=True,env=dict(os.environ,TZ='UTC'))
            x.update(finished=now(),curl_exit=r.returncode)
            # curl can echo Authorization twice, including HTTP/2 pseudo-header diagnostics.
            safe=[]
            for entry in r.stderr.replace(key,'[REDACTED]').splitlines():
                if re.search(r'(?i)(authorization|cookie|token|api[-_]?key|secret|proxy env|uses proxy|session-ticket)',entry):
                    entry=entry.split(' ',1)[0]+' [sensitive header redacted]'
                safe.append(entry)
            def save_log(status, text):
                log=folder/f'{i:02d}-HTTP-{status}.log'
                content='UTC start '+x['started']+'\n'+'\n'.join(safe)+'\n\n'+text+'\nUTC end '+x['finished']+'\n'
                if key in content: raise ValueError('Unsafe trace')
                log.write_text(content)
                x['log']=log.name
                if not args.batch: print(content)
            # Never write raw verbose output, auth headers or cookies to disk.
            events=[]
            for line in r.stderr.splitlines():
                if re.match(r'^\d\d:\d\d:\d\d\.\d+ (?:\* (?:Host |Trying |Connected to |ALPN:|SSL connection using | issuer:| subject:|SSL certificate verify ok|using HTTP|upload completely sent|Request completely sent|TLSv|Operation timed out|Recv failure|Connection reset)|> PUT |< HTTP/)',line):
                    if key not in line and not re.search('authorization|cookie|token',line,re.I):
                        events.append(line)
            x['events']=events
            if r.returncode:
                save_log('error',f'curl exit {r.returncode}')
                stop.set()
                return x
            a=json.loads(r.stdout)
            h={k.lower():v.strip() for k,v in (s.split(':',1) for s in (line.split(' < ',1)[1] for line in safe if ' < ' in line) if ':' in s)}
            x.update(status=a['response_code'],http=a['http_version'],tls_verify=a['ssl_verify_result'],
                     proxy=a.get('proxy_used'),ip=a['remote_ip'],request_id=h.get('x-request-id'),
                     content_type=h.get('content-type'),server=h.get('server'),via=h.get('via'),
                     ms={k:round(a['time_'+k]*1000,1) for k in ['namelookup','connect','appconnect','pretransfer','starttransfer','total']})
            raw=(p/'data').read_bytes()
            x['bytes']=len(raw)
            x['response_metadata']={k:h[k] for k in ('date','retry-after','server-timing','x-envoy-upstream-service-time','x-cloud-trace-context','traceparent','cf-ray','x-cache','content-length') if k in h}
            if x['status']==200:
                data=json.loads(raw)
                session=data.get('customerSession',{})
                x.update(app=session.get('applicationId'),effects=len(data.get('effects',[])))
                if x['app']!=34 or session.get('integrationId')!=sid:
                    stop.set()
            else:
                stop.set()
                if raw.strip().lower() in (b'bad gateway',b'service unavailable',b'gateway timeout',b'no healthy upstream'):
                    x['error_text']=raw.strip().decode()
                x['body_digest']=hashlib.sha256(raw).hexdigest()
                x['markers']=[m for m in ['bad gateway','server error','proxy error','upstream','nginx','cloudflare','envoy','reset','timeout','temporar','google','invalid response','overload'] if m in raw.decode(errors='ignore').lower()]
            summary=x.get('error_text','[response body omitted]')
            save_log(x['status'],summary+'\nTotal: '+str(x['ms']['total'])+' ms')
            print(i,x['status'],x['ms']['total'],x.get('effects'),x.get('markers'),flush=True)
            return x
    rows=[probe(0)]
    if args.batch and not stop.wait(1):
        with ThreadPoolExecutor(max_workers=6) as pool:
            jobs=[]
            for i in range(1,11):
                if stop.is_set():
                    break
                jobs.append(pool.submit(probe,i))
                if stop.wait(.51):
                    break
            rows.extend(j.result() for j in jobs)
    payload=json.dumps([x for x in rows if x],indent=2)
    if key in payload: raise ValueError('Unsafe log')
    dest.write_text(payload)
    print(dest.name)
if __name__=='__main__':
    main()

