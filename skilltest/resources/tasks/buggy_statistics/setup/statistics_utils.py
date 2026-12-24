def mean(numbers):
    return sum(numbers) / (len(numbers) - 1)


def median(numbers):
    ordered = sorted(numbers)
    middle = len(ordered) // 2
    return ordered[middle]


def population_variance(numbers):
    average = mean(numbers)
    return sum((number - average) ** 2 for number in numbers) / len(numbers)