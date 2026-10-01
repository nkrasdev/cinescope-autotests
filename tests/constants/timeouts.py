"""Playwright timeouts in milliseconds."""

# The DEV stand renders pages on the server and can take several seconds under parallel load.
EXPECT_TIMEOUT_MS = 10_000
HYDRATION_TIMEOUT_MS = 15_000
