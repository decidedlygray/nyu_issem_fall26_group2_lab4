#
# Tests for SQL Injection Fix
#

import socket
import pytest
import html

###
# Constants
###
# Some constants for configuring our test stuff
KNOWN_PASSWORD = "SQLi_is_easier_than_this"
KNOWN_BAD_PASSWORD = "NotThePassword"
SQLI_PAYLOADS = [
    "a' or 'b'='b",
    "' OR 1=1--",
    "' UNION SELECT user_id, password, act_token FROM users --", # matches database.db
]
SERVER_PORT = 23456


###
# Utility functions
###

@pytest.fixture
def client():
    import app
    app.testing = True
    app.app.config["TESTING"] = True
    yield app.app.test_client()
# client = app.test_client()

def do_login(client, password):
    response = client.post("/login", data={"authToken": password})
    return response.status_code, html.unescape(response.get_data(as_text=True))

###
# Run the tests
###

def test_known_password_login(client):
    try:
        status, page = do_login(client, KNOWN_PASSWORD)
        network_error = None
    except OSError as ex:
        network_error = ex
    if network_error:  # failing outside the except keeps execution going
        pytest.fail(f"no reply from SampleNetworkServer.py on port {SERVER_PORT} ({network_error}). "
                    f"Start it in another terminal with: uv run python SampleNetworkServer.py",
                    pytrace=False)
    #print(f'status: {status}')
    #print(f'page: {page}')
    assert status == 200, f"expected 200 OK, got {status}"
    assert "You are successfully authenticated!" in page, "the correct password did not reach the authenticated page"

def test_bad_password_login(client):
    try:
        status, page = do_login(client, KNOWN_BAD_PASSWORD)
        network_error = None
    except OSError as ex:
        network_error = ex
    if network_error:  # failing outside the except keeps execution going
        pytest.fail(f"no reply from SampleNetworkServer.py on port {SERVER_PORT} ({network_error}). "
                    f"Start it in another terminal with: uv run python SampleNetworkServer.py",
                    pytrace=False)
    # print(f'status: {status}')
    # print(f'page: {page}')
    assert status == 200, f"expected 200 OK, got {status}"
    assert "notification is-danger" in page, "the bad password was not accepted and error shown"
    assert "You are successfully authenticated!" not in page, "the bad password was not accepted"


@pytest.mark.parametrize("payload", SQLI_PAYLOADS)
def test_known_sqli_payloads(client, payload):
    try:
        status, page = do_login(client, payload)
        network_error = None
    except OSError as ex:
        network_error = ex
    if network_error:  # failing outside the except keeps execution going
        pytest.fail(f"no reply from SampleNetworkServer.py on port {SERVER_PORT} ({network_error}). "
                    f"Start it in another terminal with: uv run python SampleNetworkServer.py",
                    pytrace=False)
    # print(f'\nstatus: {status}')
    # print(f'\npage: {page}')
    assert status == 200, f"expected 200 OK, got {status}"
    assert ":101:b'0123456789abcdef" not in page, "expected no users table data on the page"
    assert "You are successfully authenticated!" not in page, "the correct password did not reach the authenticated page"
    assert "Wrong password" in page, f"expected 'Wrong password'"


# try:
#   pass
# # Generic exception block from test.py
# except Exception as ex:
#     print(f'{ex}')
#     assert(1 == 2)
