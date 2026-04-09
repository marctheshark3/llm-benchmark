"""Utility functions using old_name."""


def format_old_name(old_name):
    """Format the old_name value."""
    return f"Value: {old_name}"


def validate_old_name(old_name):
    """Check that old_name is not empty."""
    if not old_name:
        raise ValueError("old_name cannot be empty")
    return True
