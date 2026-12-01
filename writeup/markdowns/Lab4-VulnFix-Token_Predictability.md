## Predictable Token Generation

`secrets` draws from the operating system's cryptographic random source. `token_hex(16)` yields 128 bits of entropy as 32 hex characters, versus the old ~95 bits (16 × log₂62) from the Mersenne Twister. 

## Patch and Test Script (test_token_prediction.py)

### Patch

Add the library
![](./../img/patch01-predict_token.png)

Fix token generation
![](./../img/patch02-predict_token.png)

### Test Script


- `FakeSocket`: stands in for the DTLS/UDP socket and records what the server "sends", so no network is needed.
- `make_server()`: builds a `SmartNetworkThermometer` with `__new__` (skipping `__init__`, which needs certificates, a `.env` secret and a bound port) and sets only the attributes `processOpenCommands` uses.
- `get_tokens(server, n)`: sends `n` valid `AUTH` commands through the real `processOpenCommands`, returns the tokens, and asserts each token was actually stored (so an error reply like "Incorrect password" can't cause a false result).
- `test_tokens_not_predictable()`: saves the `random` state, collects tokens, replays the state, collects tokens again, and asserts the two lists differ.

## Test Case

1. Test Case Description:

Verify that authentication tokens issued by `SmartNetworkThermometer.processOpenCommands` cannot be predicted by an attacker who replicates the token generator's state. The test saves the generator state, has the server issue tokens, replays the saved state, has the server issue tokens again, and compares the two sets.

2. Pre Condition:

We need to add "pytest" to our uv environment to run our test script/code, so we issue `uv add --dev pytest` to add pytest to our development environment, but not to our production environment. We then need to issue `uv sync` to update our uv environment fully.

Our test code is going to test SampleNetworkServer.py.
Unpatched code uses `random.choice()` to generate 16 alphanumeric characters to be used as a token.
Our patched code uses `secrets.token_hex(16)` to generate 32 hex characters to be used as a token.
In our test code, the server object is built with __new__ (to skip __init__) and a `FakeSocket`, so no real network, certificates, or .env file are needed.
Our attacker model can save and replay the global `random` module's state.

3. Expected Result:

Running the test on the unpatched code, we will capture the saved state and be able to produce identical tokens, so our test assertion will FAIL.
When we run on the patched code, tokens created with secrets (which contain 128 bits of entropy) will not match the ones generated in our test code, and the assertion will PASS.

4. Actual Result:

Running `uv run pytest test_token_prediction.py -v -s` will test our code.
Unpatched results:
![](./../img/pytest-Predict_Token-Failed.png)

Patched results
![](./../img/pytest-Predict_Token-Passed.png)

We can see that the unpatched test produces identical tokens, while the patched test produces different tokens.

5. Post condition:

With unpatched code, the attacker is able to generate identical tokens to the server's, and would be able to generate future tokens as well.
Patched code generates tokens that an attacker is not able to reproduce, because replaying the `random` state does not work with `secrets`.

6. Pass/Fail:

| Version | Expected | Actual | Result |
| ------- | -------- | ------ | ------ |
| Unpatched (random.choice) | FAIL | Tokens Matched | FAIL |
| Patched (secrets.token_hex()) | PASS | Tokens Differed | PASS |


7. Explanation: 

The test calls the real `processOpenCommands` and sees if an attacker could replay a known generator state to reproduce the server's tokens.  With `random`, the same state always produces the same tokens. With `secrets`, the tokens are not dependent on the servers' state, so `random.setstate()` does not assist an attacker.
The test only covers a specific attack (a state replay attack). It does not prove tokens are unpredictable in general, only that tokens that come from `secrets` don't rely on the state of the server, and thus are not susceptible to an attack that captures the servers' state.

