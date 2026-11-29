def working_numbers(day: int, month: int, year: int) -> list[int]:
    digits = [int(c) for c in f"{day:02d}{month:02d}{year:04d}"]
    w1 = sum(digits)
    w2 = sum(int(c) for c in str(w1))
    w3 = w1 - 2 * int(str(day)[0])
    w4 = sum(int(c) for c in str(w3))
    return [w1, w2, w3, w4]


def build_matrix(day: int, month: int, year: int) -> dict[str, int]:
    all_digits = [int(c) for c in f"{day:02d}{month:02d}{year:04d}"]
    for n in working_numbers(day, month, year):
        all_digits += [int(c) for c in str(n)]
    counts = {str(d): all_digits.count(d) for d in range(1, 10)}
    return counts