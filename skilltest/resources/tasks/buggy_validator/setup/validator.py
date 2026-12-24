def validate_user(data):
    errors = []

    if "name" not in data:
        errors.append("Missing name")

    if not isinstance(data.get("age"), int) or data["age"] < 0:
        errors.append("Invalid age")

    if "@" not in data.get("email", ""):
        errors.append("Invalid email")

    return len(errors) == 0, errors