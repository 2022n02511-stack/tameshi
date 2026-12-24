def read_csv_records(path):
    records = []

    with open(path, "r", encoding="utf-8") as file:
        lines = file.readlines()

    headers = lines[0].strip().split(",")

    for line in lines[1:]:
        values = line.strip().split(",")
        records.append(dict(zip(headers, values)))

    return records