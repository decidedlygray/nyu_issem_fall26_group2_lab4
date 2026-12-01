
## SQL Injection Vulnerability Fix

The login process is vulnerable to SQL injection. During Lab 3 we discovered that using a simple payload (a' or 'b'='b) was enough to dump the database of the underlying application.

## The Patch

Normally, to fix this type of vulnerability we would parameterize the query. This essentially involves avoiding using Python's built in string formating tools when forming the database query, and instead passing the string with placeholder variables for execution. This causes the db driver to treat the variables as data instead of part of the database query.

In this case however, none of the code around the database query serves any purpose. By this point in execution, the password has already been checked in `verify_password()` to set `is_password`. The database call is redundant and can just be deleted.

Here is what the patch looks like:
![](./../img/lab4_vulnfix_sqli_patchdiff.png)

## The Test Case

New functions in `test_vuln0_sql_injection.py`:
 - `test_known_password_login(client)`: performs a login using a known good password to make sure the patch hasn't broken anything. This should PASS before and after the patch
 - `test_bad_password_login(client)`: performs a login using a bad password to make sure the batch hasn't broken anything with the failed login path. This should PASS before and after the patch
 - `test_known_sqli_payloads(client, payload)`: tests for the SQL injection using SQLi payloads. It is expected these FAIL before the patch and PASS after
 - `client()`: helper function, hooks to Flask test_client for app testing
 - `do_login(client, password)`: helper function, performs a test login, provided a password


1. Test Case Description

The test case determines if the login process is vulnerable to the previously identified SQL injection attack.

2. Pre Condition

The code must not be patched to review the FAIL conditions. The environment must also have pytest installed using `uv`:

```bash
uv add --dev pytest
uv sync
```

Run a copy of the `SampleNetworkServer.py` in a separate terminal on the fixed branch:
```bash
git switch vuln0-sql-injection 
uv run python SampleNetworkServer.py
```

To observe the PASS conditions, use the latest commit in the Git repo.

3. Expected Result

To execute the new test, got to the fixed branch and execute the test script:
```bash
git switch vuln0-sql-injection 
uv run pytest test_vuln0_sql_injection.py -v
```

The expected results after the patch is applied are:
```
test_vuln0_sql_injection.py::test_known_password_login PASSED
test_vuln0_sql_injection.py::test_bad_password_login PASSED
test_vuln0_sql_injection.py::test_known_sqli_payloads[a' or 'b'='b] PASSED
test_vuln0_sql_injection.py::test_known_sqli_payloads[' OR 1=1--] PASSED
test_vuln0_sql_injection.py::test_known_sqli_payloads[' UNION SELECT user_id, password, act_token FROM users --] PASSED
```

4. Actual Result

Success!

Before the patch is applied we see the expected test cases FAIL (known-good control cases PASS):
![](./../img/lab4_vulnfix_sqli_prepatch_tests.png)

After the patch, the expected test cases PASS now:
![](./../img/lab4_vulnfix_sqli_postpatch_tests.png)

5. Post Condition

The login process is no longer susceptible to SQL injection. The vulnerable code has been removed from the application and we have verified that the normal login paths remain unharmed/undamaged.

6. Pass/Fail

The tests pass and the patch was effected. The specific PASS/FAIL conditions of the pytest test have been outlined in `3. Expected Result` above.

7. Explanation

As noted in the description of `The Patch` above as well as in `The Test Case` new functions explanation: we use controls senarios of a good login as well as a login with a normal (non-sqli) bad password. Then we use common SQLi payloads to test if the login process is still vulnerable.

The control conditions are a necessary step, because the fix was essentially just completely deleting the vulnerable code. This way we know we haven't broken the login process by deleting it.


