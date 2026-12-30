import gzip

import httpx

from onerecord_conformance.receiver import NotificationReceiver


def test_the_receiver_refuses_while_unavailable_and_then_accepts():
    receiver = NotificationReceiver('127.0.0.1', 0)
    try:
        url = f'http://127.0.0.1:{receiver.port}/notifications'
        receiver.refuse_for(60)
        assert httpx.post(url, content=b'{}').status_code == 503
        receiver.refuse_for(0)
        assert httpx.post(url, content=b'{}').status_code == 204
        assert [d.accepted for d in receiver.deliveries] == [False, True]
        assert receiver.wait_for(lambda d: d.accepted, 0) is receiver.deliveries[1]
    finally:
        receiver.close()


def test_the_receiver_reads_a_chunked_compressed_body():
    receiver = NotificationReceiver('127.0.0.1', 0)
    try:
        url = f'http://127.0.0.1:{receiver.port}/notifications'
        compressed = gzip.compress(b'{"a": 1}')
        response = httpx.post(url, content=iter([compressed[:5], compressed[5:]]), headers={'Content-Encoding': 'gzip'})
        assert response.status_code == 204
        assert receiver.deliveries[0].body == b'{"a": 1}'
    finally:
        receiver.close()
