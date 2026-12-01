
## Uncaught Exception Vulnerability Fix

During Lab 3 it was discovered that SampleNetworkServer.py’s SmartNetworkThermometer.run() has a try/except block that only catches IOError exceptions. This means that any other kind of exception will break the run() loop and effectively crash the thread running the loop.

Sending a message that is not valid UTF-8 (the Lab 3 payload used was `\xc0\xff\xee`) to the incubator thermometer on UDP port 23457 raising a `UnicodeDecodeError` on the `msg.decode("utf-8")` line and raises an uncaught exception, triggeting the behavior. No login is needed.

## The Patch

The fix is to catch the exceptions the loop wasn't catching, so a bad message is ignored instead of crashing the loop. 

Specifically, we'll catch the known easy path of triggering a `UnicodeDecodeError`, as well as add a generic catch-all generic exception.

Here is what the patch looks like:
![](./../img/lab4_vulnfix_uncaught_ex_patchdiff.png)


## The Test Case

Re-using code from Lab 3 in validating the pre-patch and post-patch tests in the test case script.

New functions in `test_vuln3_uncaught_exception.py`:
- `test_thermometer_answers(token)`: control case - asks for the temperature before any bad message is sent to make sure the thermometer is up and login worked. Should PASS before and after the patch
- `test_invalid_utf8_does_not_crash_thermometer(token, bad_message)`: test case - sends a message that isn't valid UTF-8, then asks for the temperature again. Runs once for each message in BAD_MESSAGES. Should FAIL before the patch and PASS after

There are various helper functions in the Python test code: `token`, `send`, `send_msg` and `is_temperature`. These are commented in the code.


1. Test Case Description

The test case determines if the incubator's network thermometer can still be crashed by a message that is not valid UTF-8, as identified in Lab 3.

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
git switch vuln3-uncaught-exception
uv run python SampleNetworkServer.py
```

To view the PASS conditions, use the latest commit in the `vuln3-uncaught-exception` branch of the Git repo. The patch is in SampleNetworkServer.py itself. Restart the server after switching between the unpatched and patched Git branches. 


3. Expected Result

To execute the new test, got to the fixed branch and execute the test script:
```bash
git switch vuln3-uncaught-exception
uv run pytest test_vuln3_uncaught_exception.py -v
```

The expected reults after the patch is applied are:
```
test_vuln3_uncaught_exception.py::test_thermometer_answers PASSED
test_vuln3_uncaught_exception.py::test_invalid_utf8_does_not_crash_thermometer[\xc0\xff\xee] PASSED
test_vuln3_uncaught_exception.py::test_invalid_utf8_does_not_crash_thermometer[AUTH \xff] PASSED
test_vuln3_uncaught_exception.py::test_invalid_utf8_does_not_crash_thermometer[\xe2\x82] PASSED
```

4. Actual Result

Before the patch was applied we see the expected test cases FAIL (the control case PASSES). The first bad message crashes the thermometer thread, so the next GET_TEMP gets no reply. The other two bad-message tests FAIL because the thermometer is already down.

After the patch the expected test cases PASSES. The server's terminal prints `SmartNetworkThermometer: ignored a message that is not valid UTF-8` when recieving non-UTF-8 messages.

5. Post Condition

The incubator's thermometer no longer crashes from a message that is not valid UTF-8. The message is logged and ignored, and the thermometer keeps answering requests.

6. Pass/Fail

As noted in previous sections, the control cases PASS. Before the patch the test cases FAIL. After the patch they PASS.

Here is the before screenshot:
![](./../img/lab4_vulnfix_uncaught_ex_prepatch_tests.png)

Here is a screenshot of the tests after the patch:
![](./../img/lab4_vulnfix_uncaught_ex_postpatch_tests.png)

7. Explanation

The tests repeat what was found in Lab 3 for the attack then checks to make sure the thermometer is still responding (thread not down). So a PASS shows the thermometer is online.

The control cases are just to show the thermometer is online and responding properly before any attack code is executed.

