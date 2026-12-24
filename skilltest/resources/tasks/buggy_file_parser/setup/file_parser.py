def parse_config(path):
    result = {}

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            key, value = line.split("=")
            result[key] = value

    return result