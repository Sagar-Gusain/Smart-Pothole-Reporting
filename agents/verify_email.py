
import re
import dns.resolver
from typing import Any
from email_validator import validate_email, EmailNotValidError


def verify_email(state: dict[str, Any]) -> dict[str, Any]:
    """Validate the authority email address and check its mail domain."""

    email = state.get("authority_email", "")

    if not email:
        return {
            "verified_email": "",
            "email_verified": False,
            "verification_source": "",
            "verification_error": "Authority email is missing."
        }

    try:
        result = validate_email(
            email,
            check_deliverability=False
        )

        verified_email = result.normalized
        domain = result.domain

        mx_records = dns.resolver.resolve(domain, "MX")

        if not mx_records:
            raise ValueError("No MX records found for email domain.")

        return {
            "verified_email": verified_email,
            "email_verified": True,
            "verification_source": f"DNS MX records for {domain}",
            "verification_error": "",
            "retry_count": 0,
        }

    except EmailNotValidError as e:
        error = str(e)

    except dns.resolver.NXDOMAIN:
        error = "Email domain does not exist."

    except dns.resolver.NoAnswer:
        error = "Email domain has no MX records."

    except dns.exception.DNSException as e:
        error = f"DNS verification failed: {str(e)}"

    except Exception as e:
        error = str(e)

    return {
        "verified_email": "",
        "email_verified": False,
        "verification_source": "",
        "verification_error": error
    }
