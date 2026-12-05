"""A placeholder test, so that the checks have a test to run before the harness exists."""

import eval_harness


def test_the_package_can_be_imported_and_says_what_it_is() -> None:
    assert eval_harness.__doc__
