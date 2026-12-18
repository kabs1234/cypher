from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

PASSWORD = "listen-to-damn-2017"


class AccountApiTests(APITestCase):
    def sign_up(self, username: str = "ann", password: str = PASSWORD):
        return self.client.post(
            "/api/auth/signup/",
            {"username": username, "email": "ann@example.com", "password": password},
            format="json",
        )

    def use_token(self, token: str) -> None:
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    def test_signup_returns_token_that_authorises_me(self) -> None:
        response = self.sign_up()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.use_token(response.data["token"])
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.data["username"], "ann")
        self.assertEqual(set(me.data), {"id", "username", "email", "is_staff", "date_joined"})

    def test_duplicate_username_is_rejected(self) -> None:
        self.sign_up()

        response = self.sign_up()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data["errors"])

    def test_weak_password_is_rejected(self) -> None:
        response = self.sign_up(password="123")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data["errors"])

    def test_login_with_wrong_password_is_rejected(self) -> None:
        self.sign_up()

        response = self.client.post("/api/auth/login/", {"username": "ann", "password": "nope"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_returns_token_and_user(self) -> None:
        self.sign_up()

        response = self.client.post("/api/auth/login/", {"username": "ann", "password": PASSWORD}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["username"], "ann")
        self.assertTrue(response.data["token"])

    def test_logout_invalidates_token(self) -> None:
        self.use_token(self.sign_up().data["token"])

        logout = self.client.post("/api/auth/logout/")

        self.assertEqual(logout.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_patch_me_changes_email(self) -> None:
        self.use_token(self.sign_up().data["token"])

        response = self.client.patch("/api/auth/me/", {"email": "new@example.com"}, format="json")

        self.assertEqual(response.data["email"], "new@example.com")

    def test_password_change_rotates_token(self) -> None:
        old_token = self.sign_up().data["token"]
        self.use_token(old_token)

        response = self.client.post(
            "/api/auth/password/",
            {"current_password": PASSWORD, "new_password": "a-brand-new-passphrase"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["token"], old_token)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_change_with_wrong_current_password_is_rejected(self) -> None:
        self.use_token(self.sign_up().data["token"])

        response = self.client.post(
            "/api/auth/password/",
            {"current_password": "wrong", "new_password": "a-brand-new-passphrase"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("current_password", response.data["errors"])

    def test_delete_account_requires_correct_password(self) -> None:
        self.use_token(self.sign_up().data["token"])

        wrong = self.client.delete("/api/auth/me/", {"password": "wrong"}, format="json")
        right = self.client.delete("/api/auth/me/", {"password": PASSWORD}, format="json")

        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(right.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(username="ann").exists())

    def test_guest_cannot_read_me(self) -> None:
        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
