#!/usr/bin/env python3

import random
import threading

from SampleNetworkServer import SmartNetworkThermometer

# https://github.com/decidedlygray/nyu_issem_fall26_group2_lab4
# https://github.com/users/decidedlygray/projects/7/views/1

class FakeSocket:
    """Records what the server would have sent over the network."""
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append(data)


def make_server():
    server = SmartNetworkThermometer.__new__(SmartNetworkThermometer)  # skip __init__
    server.auth_secret = "test-secret"
    server.token_lock = threading.Lock()
    server.tokens = {}
    server.max_tokens = 1000
    server.token_ttl = 3600
    server.serverSocket = FakeSocket()
    return server


def get_tokens(server, n):
    tokens = []
    for _ in range(n):
        server.processCommands("AUTH test-secret", ("127.0.0.1", 9999))
        token = server.serverSocket.sent[-1].decode("utf-8")
        assert token in server.tokens, f"No token issued: {token!r}"
        tokens.append(token)
    return tokens


def test_tokens_not_predictable():
    server = make_server()

    saved_state = random.getstate()        # attacker copies generator state
    server_tokens = get_tokens(server, 5)  # server issues tokens

    random.setstate(saved_state)           # attacker replays the state
    server.tokens.clear()
    attacker_tokens = get_tokens(server, 5)

    print("server tokens:  ", server_tokens)
    print("attacker tokens:", attacker_tokens)

    assert server_tokens != attacker_tokens, "Attacker predicted the server's tokens"
