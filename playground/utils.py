def calculate_average(numbers):
    """Return the mean of numbers, or 0.0 when there are none."""
    # generators and other iterables have no len(), so materialize first
    nums = list(numbers)
    if not nums:
        return 0.0
    return sum(nums) / len(nums)


def get_user_name(user):
    """Return the user's name in upper case, or "" when the user or name is missing."""
    if not isinstance(user, dict):
        return ""
    name = user.get("name")
    if not isinstance(name, str):
        return ""
    return name.upper()
