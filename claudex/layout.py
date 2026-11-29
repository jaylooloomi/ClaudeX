"""Memory repository layout shared by the pool, search, restore and repository modules."""

# Device names Windows reserves in every directory, with or without an extension.
WINDOWS_RESERVED = frozenset({"CON", "PRN", "AUX", "NUL", *(f"{p}{n}" for p in ("COM", "LPT") for n in range(10))})


def reserved_name(name):
    return name.upper() in WINDOWS_RESERVED
