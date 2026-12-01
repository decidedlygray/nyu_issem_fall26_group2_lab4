
## Unauthenticated Command Injection Vulnerability Fix

During Lab 3 it was discovered that `SampleNetworkServer.py`'s `SmartNetworkThermometer.run()` doesn't properly parse the "open" (unauthenticated) commands (`AUTH` and `LOGOUT`).

If a message has two parts separated by a space and the first part is `AUTH` or `LOGOUT`, `run()` passes the whole message to `processCommands()` without checking for a token.

The problem then is `processCommands()` then splits the message on semicolons (`;`) and runs each command in turn, including "protected" (authenticated) ones. So a message like `AUTH wrong_password;GET_TEMP` runs `GET_TEMP` without checking if the source is authenticated.

## The Patch

The fix, as proposed in our Lab 3 writeup, is to split `processCommands()` into two functions so open and protected commands are handled separately, and a protected command only runs after the token is validated.

The `processCommands()` has been split into two new functions:
- `processOpenCommands(msg, addr)`: 
- `processProtectedCommands(msg, addr)`:

Then `SampleNetworkServer.py` had `SmartNetworkThermometer.run()` refactored to call these in the proper place. See the patch details below.

Here is the patch:
![](./../img/lab4_vulnfix_cmd_inj_patchdiff_1.png)
![](./../img/lab4_vulnfix_cmd_inj_patchdiff_2.png)
![](./../img/lab4_vulnfix_cmd_inj_patchdiff_3.png)


## The Test Case

Reusing the attack from Lab 3 in validating the pre-patch and post-patch tests in the test case script. The test cases sends messages to the incubator thermometer on UDP port 23457.

Like the other fixes, there are control cases to make sure "happy path"/good code isn't broken by the fix.

New functions in `test_vuln1_unauth_cmd_inj.py`:
- `test_login_and_get_temp(token)`: control case - logs in and gets the temp. Should PASS on both
- `test_wrong_password_rejected()`: control case - attempts auth with wrong password, making sure `Incorrect Password` is returned. Should PASS on both
- `test_logout_ends_session(token)`: control case - makes sure sessions can be ended. Should PASS on both
- `test_open_command_cannot_run_protected_command(injection)`: test case - runs for each of the injection attempts on open commands. FAIL on pre-patch and PASS after patch

There are various helper functions in the Python test code: `token`, `send`, `send_msg` and `is_temperature`. These are commented in the code.


1. Test Case Description

The test cases determine if a "protected" command can still be run without logging in, by adding it after an "open" command (`AUTH` or `LOGOUT`) and a semicolon.

2. Pre Condition

The code must not be patched to review the FAIL conditions. The environment must also have pytest installed using `uv`:

```bash
uv add --dev pytest
uv sync
```

There must be a local ".env" file with INCUBATOR_AUTH_SECRET defined. To do this quickly, if you don't already have one:
```bash
echo "INCUBATOR_AUTH_SECRET=somekindasecret">.env
```

Run a copy of the `SampleNetworkServer.py` in a separate terminal on the fixed branch:
```bash
git switch vuln1-unauth-cmd-inj
uv run python SampleNetworkServer.py
```

To view the FAIL conditions, use the "Tests w no patch" commit in the `vuln1-unauth-cmd-inj` branch, which has the test but not the patch. To view the PASS conditions, use the latest commit in the branch. The patch is in SampleNetworkServer.py itself, so restart the server after switching between the unpatched and patched commits.

3. Expected Results

To execute the new test, go to the fixed branch and execute the test script:
```bash
git switch vuln1-unauth-cmd-inj
uv run pytest test_vuln1_unauth_cmd_inj.py -v
```

The expected results after the patch is applied are:
```
test_vuln1_unauth_cmd_inj.py::test_login_and_get_temp PASSED
test_vuln1_unauth_cmd_inj.py::test_wrong_password_rejected PASSED
test_vuln1_unauth_cmd_inj.py::test_logout_ends_session PASSED
test_vuln1_unauth_cmd_inj.py::test_open_command_cannot_run_protected_command[AUTH wrong_password;GET_TEMP] PASSED
test_vuln1_unauth_cmd_inj.py::test_open_command_cannot_run_protected_command[LOGOUT not_a_token;GET_TEMP] PASSED
```

4. Actual Result

The patch and test cases work. Before the patch is applied we see the expected test cases FAIL (the control cases PASS). After the patch the expected test cases PASS. Both attack messages get only `Bad Command`, and no temperature is sent. See "6. Pass/Fail" section below for screenshots.

5. Post Condition

A protected command can no longer be run without logging in by adding it behind a semicolon (`;`) after `AUTH` or `LOGOUT`. The server replies `Bad Command` and runs nothing.

6. Pass/Fail

As noted in previous sections, the control cases PASS before and after the patch. Before the patch the test cases FAIL. After the patch they PASS.

Here is the before screenshot:
![](./../img/lab4_vulnfix_cmd_inj_prepatch_tests.png)

Here is a screenshot of the tests after the patch:
![](./../img/lab4_vulnfix_cmd_inj_postpatch_tests.png)

7. Explanation

The test cases repeat the attack outlined in Lab 3, with both "open" commands and check that no temperature comes back (i.e. command is not executed). They also check that the reply is `Bad Command`, so a server that isn't answering at all can't make them PASS.

The control cases show that previous functinoality isn't affected by the patch.



