"""Three fictional membership-support examples."""
POLICY = (
    "Members may suspend their membership once per calendar year. "
    "A suspension can last up to 30 days. "
    "Suspension requests must be submitted through the member portal."
)

CASES = (
    ("supported", "Suspension requests must be submitted through the member portal."),
    ("unsupported", "Members receive a free welcome kit."),
    (
        "mixed",
        "Members may suspend their membership once per calendar year. "
        "Members receive a free welcome kit.",
    ),
)
