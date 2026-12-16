"""Run against the idle private QA candidate. Saturation briefly rejects new TLS."""
import socket
import ssl
import sys
import time
from contextlib import ExitStack
from pathlib import Path

address = ('127.0.0.1', 9444)
host = 'lam3i-qa.localhost'
context = ssl.create_default_context(cafile=str(Path(sys.argv[1]) / 'accept/cert.pem'))


def fetch():
    with socket.create_connection(address, timeout=2) as raw:
        with context.wrap_socket(raw, server_hostname=host) as conn:
            conn.sendall(f'GET / HTTP/1.1\r\nHost: {host}:9444\r\nConnection: close\r\n\r\n'.encode())
            assert conn.recv(1024).split()[1] == b'200'


def stalled(stack):
    conn = stack.enter_context(socket.create_connection(address, timeout=7))
    outgoing = ssl.MemoryBIO()
    client = context.wrap_bio(ssl.MemoryBIO(), outgoing, server_hostname=host)
    try:
        client.do_handshake()
    except ssl.SSLWantReadError:
        conn.sendall(outgoing.read())
    assert conn.recv(8192)  # Leave the server waiting for the client Finished.
    return conn


if __name__ == '__main__':
    fetch()
    for cycle in range(2):
        with ExitStack() as stack:
            start = time.monotonic()
            pending = [stalled(stack) for _ in range(7)]
            for _ in range(3):
                fetch()
            assert time.monotonic() - start < 4
            pending.append(stalled(stack))
            with socket.create_connection(address, timeout=1) as excess:
                assert excess.recv(1) == b''
            for conn in pending:
                while conn.recv(8192):
                    pass
                assert 4.5 < time.monotonic() - start < 7
            fetch()
            print('PASS cycle', cycle + 1, 'concurrent HTTPS, cap, timeout and recovery')
