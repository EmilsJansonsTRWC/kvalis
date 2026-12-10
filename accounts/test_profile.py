from django.urls import reverse


def test_profile_requires_login(client):
    assert client.get(reverse("profile")).status_code == 302


def test_profile_updates_user(client, alice):
    client.force_login(alice)
    response = client.post(
        reverse("profile"), {"username": "alice2", "email": "alice@example.com"}
    )
    assert response.status_code == 200
    assert "saglabāts" in response.content.decode()
    alice.refresh_from_db()
    assert (alice.username, alice.email) == ("alice2", "alice@example.com")


def test_duplicate_username_is_rejected(client, alice, bob):
    client.force_login(alice)
    response = client.post(reverse("profile"), {"username": "bob", "email": "a@example.com"})
    assert response.status_code == 200
    alice.refresh_from_db()
    assert alice.username == "alice"


def test_invalid_email_is_rejected(client, alice):
    client.force_login(alice)
    client.post(reverse("profile"), {"username": "alice", "email": "nav-epasts"})
    alice.refresh_from_db()
    assert alice.email != "nav-epasts"


def test_password_change_page_is_available(client, alice):
    client.force_login(alice)
    assert client.get(reverse("password_change")).status_code == 200