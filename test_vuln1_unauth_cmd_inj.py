#
# Tests for Command Injection Vuln on SampleNetworkServer
#

import socket
import pytest

import os
from dotenv import dotenv_values

import re

###
# Constants
###

THERMOMETER = ("127.0.0.1", 23457)
REPLY_TIMEOUT = 2  # seconds to wait for each reply
MORE_REPLIES_TIMEOUT = 0.5

# From Lab 3 - commands after the ";" split get executed
INJECTIONS = [
    b"AUTH wrong_password;GET_TEMP",
    b"LOGOUT not_a_token;GET_TEMP",
]

# for getting the .env stuff
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

###
# Utility functions
###

def send(message):
    # Send one UDP message to the thermometer without waiting for a reply
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(message, THERMOMETER)

def send_msg(message):
    # Send one UDP message to the thermometer; return its reply (b"" if none within REPLY_TIMEOUT)
    # with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
    #     s.settimeout(REPLY_TIMEOUT)
    #     s.sendto(message, THERMOMETER)
    #     try:
    #         return s.recv(1024)
    #     except TimeoutError:
    #         return b""
    replies = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(REPLY_TIMEOUT)
        s.sendto(message, THERMOMETER)
        try:
            while True:
                replies.append(s.recv(1024))
                s.settimeout(MORE_REPLIES_TIMEOUT)
        except TimeoutError:
            return replies

def is_temperature(reply):
    # True if reply is a GET_TEMP answer, e.g. 318.123456
    try:
        # validate returned val
        float(reply)
        return True
    except ValueError:
        return False

@pytest.fixture(scope="module")
def token():
    #Log into the thermometer with the real secret from .env; return the session token
    secret = dotenv_values(os.path.join(PROJECT_ROOT, ".env")).get("INCUBATOR_AUTH_SECRET")
    if not secret:
        pytest.fail("INCUBATOR_AUTH_SECRET is not set in .env", pytrace=False)

    # reply = send_msg(b"AUTH " + secret.encode())
    replies = send_msg(b"AUTH " + secret.encode() + b";")
    if not replies:
        pytest.fail(f"no reply from SampleNetworkServer.py"
                    f" Start it w: uv run python SampleNetworkServer.py", pytrace=False)
    # if not re.fullmatch(rb"[A-Za-z0-9]{16}", reply):
    #     pytest.fail(f"expected a 16 char session token, got {reply!r}", pytrace=False)
    
    tok = replies[0]
    # print(f'tok: {tok}')
    if len(replies) != 1 or len(tok) != 16 or not tok.isalnum():
        pytest.fail(f"expected a 16-character session token, got {replies}", pytrace=False)
    yield tok # playing w generator

    # test cleanup
    send(b"LOGOUT " + tok)


###
# Run the tests
###

def test_login_and_get_temp(token):
    # control case - run protected command
    replies = send_msg(token + b";GET_TEMP")
    assert len(replies) == 1 and is_temperature(replies[0]), \
        f"expected one temperature reply, got {replies!r}"


def test_wrong_password_rejected():
    # control case - use a bad password, shouldn't crash or act weird
    replies = send_msg(b"AUTH wrong_password")
    assert replies == [b"Incorrect password"], f"expected Incorrect password, got {replies}"


def test_logout_ends_session(token):
    # control case - shouldn't be able to use token after logout
    send(b"LOGOUT " + token)  # LOGOUT has no reply
    replies = send_msg(token + b";GET_TEMP")
    assert replies == [b"Bad Token\n"], f"expected Bad Token after LOGOUT, got {replies}"


@pytest.mark.parametrize("injection", INJECTIONS) # loop over INJECTIONS
def test_open_command_cannot_run_protected_command(injection):
    # test case - shouldnt run trailing command injected after AUTH or LOGOUT
    replies = send_msg(injection)

    # without logging in, GET_TEMP should not return a temp
    temperature_replies = [r for r in replies if is_temperature(r)]
    assert len(temperature_replies) == 0, (
        f"GET_TEMP ran without logging in.\n"
        f"Temperature replies: {temperature_replies}\n"
        f"All replies: {replies}"
    )
    # we should get bad command back
    assert replies == [b"Bad Command\n"], f"expected only Bad Command, got {replies}"


