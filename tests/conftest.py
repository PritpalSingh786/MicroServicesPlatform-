import uuid

import pytest

from helpers import PASSWORD, REGISTER, Account, Client, make_png


@pytest.fixture
def client() -> Client:
    """Gateway client with a fresh fake IP + cookie jar."""
    return Client()


@pytest.fixture
def make_user():
    """Factory: registers a user (fresh IP each time) and, by default, verifies the e-mail address."""
    def _make(prefix="u", verify=True, password=PASSWORD) -> Account:
        user_id = f"{prefix}_{uuid.uuid4().hex[:10]}"
        acct = Account(user_id=user_id, email=f"{user_id}@example.com".lower(), password=password)
        r = Client().gql(REGISTER, {"input": {"userId": acct.user_id, "email": acct.email, "password": password}})
        assert r.ok, r
        if verify:
            acct.verify()
        return acct
    return _make


@pytest.fixture
def user(make_user) -> Account:
    return make_user()


@pytest.fixture
def session(user):
    """Logged-in (mobile platform) session of a fresh verified user."""
    return user.login("mobile")


@pytest.fixture
def png():
    return make_png()


@pytest.fixture
def png_file():
    def _f(name="pic.png", color=(255, 0, 0)):
        return (name, make_png(*color), "image/png")
    return _f
