#
# Tests for Uncaught Exception on SampleNetworkServer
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
BAD_MESSAGES = [
    b"\xc0\xff\xee",  # invalid start byte (Lab 3 payload)
    b"AUTH \xff",     # real command followed by an invalid byte
    b"\xe2\x82",      # cut off character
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
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(REPLY_TIMEOUT)
        s.sendto(message, THERMOMETER)
        try:
            return s.recv(1024)
        except TimeoutError:
            return b""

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

    reply = send_msg(b"AUTH " + secret.encode())
    if not reply:
        pytest.fail(f"no reply from SampleNetworkServer.py"
                    f" Start it w: uv run python SampleNetworkServer.py", pytrace=False)
    if not re.fullmatch(rb"[A-Za-z0-9]{16}", reply):
        pytest.fail(f"expected a 16 char session token, got {reply!r}", pytrace=False)
    
    return reply


###
# Run the tests
###

def test_thermometer_answers(token):
    #Baseline: before any bad message, the thermometer returns the temp
    reply = send_msg(token + b";GET_TEMP")
    assert is_temperature(reply), f"expected a temperature, got {reply!r}"


@pytest.mark.parametrize("bad_message", BAD_MESSAGES)
def test_invalid_utf8_does_not_crash_thermometer(token, bad_message):
    #After a message that is not valid UTF-8, the thermometer still returns the temp
    #Make sure a failure below is caused by this message, not by an earlier one.
    if not send_msg(token + b";GET_TEMP"):
        pytest.fail("the thermometer was already down before this message was sent "
                    "(an earlier bad message crashed it)", pytrace=False)

    send(bad_message)
    reply = send_msg(token + b";GET_TEMP")

    assert reply, "no reply after the bad message: the thermometer thread crashed"
    assert is_temperature(reply), f"expected a temperature, got {reply!r}"

