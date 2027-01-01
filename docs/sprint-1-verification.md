# Verification

Run python -m pytest -q with the pinned dependencies. The tests use isolated account and row doubles and simulated SDK responses for provisioning. Live access requires a configured test project.

1. Run provisioning twice and inspect the ten tables and indexes. Confirm permissions against permissions.md.
2. In a disposable test project set DEMO_ENABLED=true temporarily. Use a temporary key with users.read, users.write, rows.read and rows.write. Run python -m scripts.seed_demo twice with the same password at the hidden prompt. Confirm ten accounts with mockpaper-demo-* IDs and demo=true profiles. Disable seeding and restore the runtime key.
3. Run python -m scripts.check_permissions with the demo password. It uses a session-only client to check own read, denied cross-user read and denied direct update, then revokes the session.
4. Register a fresh account. Check duplicate email, mismatched passwords and invalid credentials. Sign in, refresh, edit the profile, then refresh again. Confirm a student gets HTTP 403 from /api/admin/users. Verify logout and HTTP 401 from /api/auth/me.
5. Promote a verified test account using the README command. Refresh and check the admin directory. With more than 20 accounts, verify pagination. Check the session cookie attributes in browser developer tools.
