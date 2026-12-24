def filter_even(numbers):
    return [number for number in numbers if number % 2 == 1]


def remove_duplicates(items):
    return list(set(items))


def sort_numbers(numbers):
    numbers.sort()
    return numbers