import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.fixture
def alice(db):
    return User.objects.create_user("alice", password="test12345")


@pytest.fixture
def bob(db):
    return User.objects.create_user("bob", password="test12345")


@pytest.fixture
def carol(db):
    return User.objects.create_user("carol", password="test12345")