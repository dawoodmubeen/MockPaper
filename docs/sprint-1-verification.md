# Verification

Run python -m pytest -q with the pinned dependencies. The tests use isolated account and row doubles and simulated SDK responses for provisioning. Live access requires a configured test project.

1. Run provisioning twice and inspect the ten tables and indexes. Confirm permissions against permissions.md.
2. In a disposable test project set DEMO_ENABLED=true temporarily. Use a temporary key with users.read, users.write, rows.read and rows.write. Run python -m scripts.seed_demo twice. Confirm ten accounts with mockpaper-demo-* IDs and demo=true profiles. Disable seeding. Demo users have no passwords.
3. Run python -m scripts.check_permissions with a temporary sessions.write key. Restore the runtime key afterward. It creates a temporary demo session and uses a session-only client to check own read, denied cross-user read and denied direct update, then revokes the session.
4. Sign in using Google. Cancel a sign-in and verify the retry message. Sign in again and confirm there is one profile, then refresh, edit the profile, then refresh again. Confirm a student gets HTTP 403 from /api/admin/users. Verify logout and HTTP 401 from /api/auth/me.
5. Promote a verified test account using the README command. Refresh and check the admin directory. With more than 20 accounts, verify pagination. Check the session cookie attributes in browser developer tools.
