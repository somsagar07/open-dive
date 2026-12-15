"""Expose only the disposable Xvfb socket to Writer's private network namespace."""
import os
import select
import socket
import subprocess
import sys
import threading


def relay(client, path):
    with client, socket.socket(socket.AF_UNIX) as upstream:
        upstream.connect(path)
        while True:
            for source in select.select([client, upstream], [], [])[0]:
                data = source.recv(65536)
                if not data:
                    return
                (client if source is upstream else upstream).sendall(data)


def listen(server, path):
    while True:
        client, _ = server.accept()
        threading.Thread(target=relay, args=(client, path), daemon=True).start()


if __name__ == "__main__":
    path = "/tmp/.X11-unix/X" + os.environ["DISPLAY"][1:]
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(chr(0) + path)
        server.listen()
        threading.Thread(target=listen, args=(server, path), daemon=True).start()
        sys.exit(subprocess.call(sys.argv[1:]))
