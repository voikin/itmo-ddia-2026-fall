# Минимальный RESP-клиент на сокетах, без зависимостей.
import socket


class RedisError(Exception):
    pass


class Redis:
    def __init__(self, host="redis", port=6379, timeout=30.0):
        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._rfile = self._sock.makefile("rb")

    def close(self):
        try:
            self._rfile.close()
        finally:
            self._sock.close()

    def command(self, *args):
        out = [b"*%d\r\n" % len(args)]
        for a in args:
            b = a if isinstance(a, bytes) else str(a).encode()
            out.append(b"$%d\r\n%s\r\n" % (len(b), b))
        self._sock.sendall(b"".join(out))
        return self._read()

    def _read(self):
        line = self._rfile.readline()
        if not line:
            raise RedisError("connection closed")
        t, body = line[:1], line[1:-2]
        if t == b"+":
            return body.decode()
        if t == b"-":
            raise RedisError(body.decode())
        if t == b":":
            return int(body)
        if t == b"$":
            n = int(body)
            return None if n == -1 else self._rfile.read(n + 2)[:-2]
        if t == b"*":
            n = int(body)
            return None if n == -1 else [self._read() for _ in range(n)]
        raise RedisError("bad reply %r" % line)
