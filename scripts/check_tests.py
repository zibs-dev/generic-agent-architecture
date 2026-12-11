"""Run the credential-free suite and signal that every discovered test completed."""
import sys
import unittest


if __name__ == "__main__":
    loader = unittest.defaultTestLoader
    for module in ("test_framework.py", "test_release.py"):
        if not loader.discover("tests", pattern=module).countTestCases():
            sys.exit(f"Required suite is missing or empty: {module}")
    result = unittest.TextTestRunner(verbosity=2).run(loader.discover("tests"))
    if not result.testsRun or not result.wasSuccessful() or result.skipped:
        sys.exit("The deterministic suite must pass with tests run and none skipped.")
    print("GAA deterministic suite completed")
