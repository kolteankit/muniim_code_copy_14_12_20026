import pyotp


class MFAService:
    @staticmethod
    def generate_secret() -> str:
        """
        Generates a new Base32 secret for TOTP MFA.
        """
        return pyotp.random_base32()

    @staticmethod
    def get_provisioning_uri(secret: str, email: str, issuer_name: str = "Muniim Platform Control") -> str:
        """
        Generates a standard otpauth:// URI for authenticator apps (Google Authenticator, Authy).
        """
        totp = pyotp.TOTP(secret)
        return totp.provisioning_uri(name=email, issuer_name=issuer_name)

    @staticmethod
    def verify_totp(secret: str, code: str) -> bool:
        """
        Verifies a 6-digit TOTP code against the secret (allowing 1 interval window for clock drift).
        """
        if not secret or not code:
            return False
        totp = pyotp.TOTP(secret)
        return totp.verify(str(code).strip(), valid_window=1)
