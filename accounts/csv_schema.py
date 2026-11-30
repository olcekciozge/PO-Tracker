"""One ordered column contract for account imports and blank templates."""

ACCOUNT_IMPORT_COLUMNS = (
    "username", "role", "first_name", "last_name", "email",
    "student_number", "department_code",
)
EXPECTED_COLUMNS = set(ACCOUNT_IMPORT_COLUMNS[:2])
OPTIONAL_COLUMNS = set(ACCOUNT_IMPORT_COLUMNS[2:])
