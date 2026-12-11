# One-time token kinds -> lifetime in seconds
VERIFY_EMAIL = "email_verify"
RESET_PASSWORD = "password_reset"
SECURE_RESET = "pwd_reset"
TOKEN_TTL = {VERIFY_EMAIL: 300, RESET_PASSWORD: 300, SECURE_RESET: 180}

REQUEST_ID_HEADER = "X-Request-ID"
LOGOUT_CHANNEL = "logout:{user_id}:{device_id}"
