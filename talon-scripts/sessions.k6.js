import http from 'k6/http';
import crypto from 'k6/crypto';
import encoding from 'k6/encoding';
import exec from 'k6/execution';
import { Trend, Counter } from 'k6/metrics';

const pool = JSON.parse(open(__ENV.POOL_FILE));
const closed = __ENV.MODE === 'closed';
const size = Number(__ENV.SELLERS);
const rate = Number(__ENV.RPS);
const mock = __ENV.LOCAL_PORT;
const base = mock ? 'http://127.0.0.1:' + Number(mock) : 'https://ezrx.asia-southeast1.talon.one';
const key = mock ? 'local' : __ENV.TALON_INTEGRATION_KEY_34;
const duration = new Trend('session_ms', true);
const errors = new Counter('session_errors');
export const options = {
  scenarios: { sessions: {executor: 'constant-arrival-rate', rate, timeUnit:'1s',
    duration: __ENV.SECONDS_COUNT + 's', preAllocatedVUs: Math.min(100, Math.max(4,rate*3)),
    maxVUs: Math.min(500,Math.max(10,rate*10)), gracefulStop:'35s'} },
  systemTags: ['status','method','name','scenario','error_code'],
  maxRedirects: 0,
};

function send(probe) {
  const id = 'phil-test-session-' + encoding.b64encode(crypto.randomBytes(18),'rawurl');
  const sellers = new Set();
  while (sellers.size < size) sellers.add(Math.floor(Math.random()*pool.length));
  const expected = new Map();
  const items = [];
  for (const i of sellers) {
    const row = pool[i];
    for (const cid of row.ids) expected.set(cid, row.seller);
    items.push({sku:'PHIL-'+(i+1), name:'PhilTest', price:500+Math.floor(Math.random()*501),
      quantity:1, attributes:{sellerId:row.seller}});
  }
  const persist = closed && !probe;
  const state = persist ? 'closed' : 'open';
  const start = Date.now();
  const res = http.put(base+'/v2/customer_sessions/'+id+'?dry='+(!persist),
    JSON.stringify({customerSession:{state, cartItems:items},
      runRuleEngine:true, responseContent:['customerSession']}),
    {headers:{Authorization:'ApiKey-v1 '+key,'Content-Type':'application/json'},
     tags:{name:probe?'preflight':__ENV.MODE},timeout:'30s',redirects:0});
  const elapsed = Date.now()-start;
  let data = {};
  try {data = res.json() || {};} catch (_) {}
  const session = data.customerSession || {};
  const effects = data.effects || [];
  const campaigns = new Set();
  const matched = new Set();
  for (const e of effects) {
    if (expected.has(e.campaignId) && /^setDiscount/.test(e.effectType)) {
      campaigns.add(e.campaignId);
      matched.add(expected.get(e.campaignId));
    }
  }
  const ok = res.status >= 200 && res.status < 300 && session.applicationId===34 &&
    session.integrationId===id && session.state===state;
  if (probe) {
    if (!ok || matched.size===0)
      exec.test.abort('Preflight failed: HTTP '+res.status+', app '+session.applicationId+
        ', matching sellers '+matched.size+'. No measured traffic sent.');
    return;
  }
  duration.add(elapsed,{http:String(res.status), valid:String(ok), campaigns:String(campaigns.size),
    matched:String(matched.size), effects:String(effects.length)});
  errors.add(ok ? 0 : 1);
  if ([401,403,429].includes(res.status) || (session.applicationId && session.applicationId!==34))
    exec.test.abort('Stopped on HTTP '+res.status+' / app '+session.applicationId);
}

export function setup() { send(true); }
export default function () {
  if (exec.scenario.iterationInTest < rate * Number(__ENV.SECONDS_COUNT)) send(false);
}
