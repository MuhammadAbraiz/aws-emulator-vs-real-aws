"""Known problems in the emulator version pinned in CI. Remove an entry when its test passes."""

ISSUES = "https://github.com/aws/aws-emulator/issues/"
KNOWN_FAILURES = {
    "test_cors_from_template_is_applied": ISSUES + "678",
    "test_allowed_pattern_rejects_bad_value[w64]": ISSUES + "637",
    "test_allowed_pattern_rejects_bad_value[ww]": ISSUES + "637",
    "test_allowed_pattern_rejects_bad_value[az1000]": ISSUES + "637",
}
