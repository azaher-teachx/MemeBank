from .base_test_class import BaseTestClass

class SettingsTests(BaseTestClass):
    def test_profile_settings_accessible_logged_in(self):
        self.createTestUser()
        with self.logged_in_context():
            response = self.client.get('/settings/profile')
            self.assertEqual(response.status_code, 200)
            self.assertIn('Profile Settings', response.text)
            self.assertIn('name="description"', response.text)

    def test_profile_settings_accessible_anonymous(self):
        response = self.client.get('/settings/profile')
        self.assertEqual(response.status_code, 302)
        self.assertStartsWith(response.location, "/login")

    def test_profile_settings_update(self):
        self.createTestUser()
        with self.logged_in_context():
            response = self.client.post('/settings/profile', data=dict(
                description='Hello from unit tests',
                username_colour='#abcdef',
            ))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.location, '/settings/profile')

    def test_account_settings_accessible_logged_in(self):
        self.createTestUser()
        with self.logged_in_context():
            response = self.client.get('/settings/account')
            self.assertEqual(response.status_code, 200)
            self.assertIn('Account Settings', response.text)
            self.assertIn('name="email"', response.text)

    def test_account_settings_accessible_anonymous(self):
        response = self.client.get('/settings/account')
        self.assertEqual(response.status_code, 302)
        self.assertStartsWith(response.location, "/login")

    def test_account_settings_update_names(self):
        user_id = self.createTestUser()
        with self.logged_in_context():
            response = self.client.post('/settings/account', data=dict(
                first_name='Updated',
                last_name='Name',
                email=SettingsTests.TEST_USER_EMAIL_TEMPLATE.format(user_id),
            ))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.location, '/settings/account')