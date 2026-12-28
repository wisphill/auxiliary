"""Offline tests for the shared campaign client."""
import io
import unittest
from contextlib import redirect_stdout
from email.utils import formatdate
from unittest.mock import Mock, patch

import talon_seller_fill as fill
import talon_seller_enable as enable


def reply(code, retry='', data=None):
    response = Mock(status_code=code, headers={'Retry-After': retry}, content=b'{}')
    response.json.return_value = data or {}
    return response


class AdaptivePacing(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.now = 1000.
        self.starts = []
        self.queue = []
        self.enterContext(patch.object(fill.time, 'monotonic', lambda: self.now))
        self.enterContext(patch.object(fill.time, 'sleep', self.advance))
        self.enterContext(patch.object(fill.stop, 'wait', self.advance))
        self.enterContext(patch.object(fill.random, 'uniform', return_value=.25))
        self.enterContext(patch.object(fill.local, 'session', Mock(request=self.request), create=True))
        self.enterContext(patch.dict(fill.paces, clear=True))

    def advance(self, delay):
        self.now += delay
        return False

    def request(self, method, url, **kwargs):
        self.starts.append((method, self.now))
        return self.queue.pop(0)

    def test_backoff_then_gradual_recovery_across_ids(self):
        self.queue = [reply(429, '7'), reply(429), reply(200)] + [reply(200) for _ in range(20)]
        fill.limited('GET', '/campaigns/1')
        pace = next(iter(fill.paces.values()))
        self.assertAlmostEqual(pace.rate, fill.MAX_RATE / 4 + .1)
        self.assertGreaterEqual(self.starts[1][1] - self.starts[0][1], 7)
        self.assertGreaterEqual(self.starts[2][1] - self.starts[1][1], 2)
        for n in range(2,22):
            old = pace.rate
            fill.limited('GET', f'/campaigns/{n}')
            self.assertAlmostEqual(self.starts[-1][1] - self.starts[-2][1], 1/old)
            self.assertGreaterEqual(pace.rate, old)
        self.assertEqual(pace.rate, fill.MAX_RATE)

    def test_date_and_invalid_retry_after(self):
        with patch.object(fill.time, 'time', return_value=1000):
            self.assertEqual(fill.retry_after(formatdate(1030, usegmt=True)), 30)
            self.assertEqual(fill.retry_after('broken'), 0)
            self.assertEqual(fill.retry_after(None), 0)

    def test_post_is_reconciled_by_caller(self):
        self.queue = [reply(429, '6'), reply(200)]
        with self.assertRaises(fill.Throttled) as error:
            fill.limited('POST', '/campaigns', {})
        self.assertGreaterEqual(error.exception.delay, 6)
        fill.limited('GET', '/campaigns')
        self.assertEqual(self.starts, [('POST',1000.),('GET',1000.)])

    def test_enable_reads_before_retrying_put(self):
        spec = dict(name='test', tags=[], state='disabled', activeRulesetId=3)
        item = dict(spec, id=1, applicationId=34)
        running = dict(item, state='enabled', frontendState='running')
        self.queue = [reply(200,data=item), reply(429,'9'), reply(200,data=item),
                      reply(200), reply(200,data=running)]
        self.assertEqual(enable.enable(1,spec), 'enabled')
        self.assertEqual([x[0] for x in self.starts], ['GET','PUT','GET','PUT','GET'])
        self.assertGreaterEqual(self.starts[3][1] - self.starts[1][1], 9)

    def test_persistent_throttling_stops(self):
        self.queue = [reply(429)] * 6
        with self.assertRaisesRegex(RuntimeError, 'retry limit'):
            fill.limited('GET','/campaigns?skip=100')
        self.assertEqual(len(self.starts), 6)
        self.assertEqual(next(iter(fill.paces.values())).rate, fill.MIN_RATE)


if __name__ == '__main__':
    unittest.main()
