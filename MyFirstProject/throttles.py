from rest_framework.throttling import ScopedRateThrottle


class LoginRateThrottle(ScopedRateThrottle):
    scope = "login"


class RefreshTokenRateThrottle(ScopedRateThrottle):
    scope = "refresh"


class RegisterRateThrottle(ScopedRateThrottle):
    scope = "register"


class ChangePasswordRateThrottle(ScopedRateThrottle):
    scope = "change_password"