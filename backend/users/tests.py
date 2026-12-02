from rest_framework.test import APITestCase

from users.models import User


class AuthApiTests(APITestCase):
    def test_register_login_and_me(self):
        response = self.client.post('/api/auth/register/', {
            'email': 'new@test.local', 'password': 'Str0ng-pass-42',
            'first_name': 'Іван', 'last_name': 'Франко', 'role': 'teacher'})
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)

        tokens = self.client.post('/api/auth/token/', {'email': 'new@test.local',
                                                       'password': 'Str0ng-pass-42'}).data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        me = self.client.get('/api/auth/me/').data
        self.assertEqual((me['email'], me['role'], me['full_name']), ('new@test.local', 'teacher', 'Іван Франко'))

    def test_cannot_register_as_admin_or_with_weak_password(self):
        response = self.client.post('/api/auth/register/', {
            'email': 'hacker@test.local', 'password': 'Str0ng-pass-42', 'role': 'admin'})
        self.assertEqual(response.status_code, 400)
        response = self.client.post('/api/auth/register/', {'email': 'weak@test.local', 'password': '123'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_role_cannot_be_changed_via_me(self):
        user = User.objects.create_user(email='s@test.local', password='x', role=User.Role.STUDENT)
        self.client.force_authenticate(user)
        self.client.patch('/api/auth/me/', {'role': 'admin', 'first_name': 'New'})
        user.refresh_from_db()
        self.assertEqual((user.role, user.first_name), (User.Role.STUDENT, 'New'))
