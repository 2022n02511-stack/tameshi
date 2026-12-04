def add(a, b):
    """Return the sum of a and b.

    Parameters
    ----------
    a : int | float
        First operand.
    b : int | float
        Second operand.

    Returns
    -------
    int | float
        The result of a + b.
    """
    return a + b


def subtract(a, b):
    """Return the difference of a and b.

    Returns ``a - b``.
    """
    return a - b


def multiply(a, b):
    """Return the product of a and b.

    Returns ``a * b``.
    """
    return a * b


def divide(a, b):
    """Return the division of a by b.

    Parameters
    ----------
    a : int | float
        Numerator.
    b : int | float
        Denominator.

    Returns
    -------
    int | float
        The result of ``a / b``.

    Raises
    ------
    ZeroDivisionError
        If ``b`` is zero.
    """
    if b == 0:
        raise ZeroDivisionError("division by zero")
    return a / b