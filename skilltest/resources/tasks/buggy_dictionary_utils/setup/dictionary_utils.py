def get_nested(data, keys, default=None):
    current = data

    for key in keys:
        current = current[key]

    return current


def merge_dicts(first, second):
    first.update(second)
    return first