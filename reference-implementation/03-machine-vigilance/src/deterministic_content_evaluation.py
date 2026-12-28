"""Independent deterministic document structure evaluation."""


def is_empty(value):
    return value is None or (
        isinstance(value, str) and not value.strip()
    )


def column_label(index):
    label = ""
    number = index + 1

    while number:
        number, remainder = divmod(number - 1, 26)
        label = chr(65 + remainder) + label

    return label


def check_unlabeled_populated_columns(content):
    findings = []

    sheets = content["sheets"]

    if not isinstance(sheets, list) or not sheets:
        raise ValueError("Invalid document sheet structure.")

    for sheet in sheets:
        sheet_name = sheet["sheet_name"]
        columns = sheet["columns"]
        rows = sheet["rows"]

        if not isinstance(columns, list) or not isinstance(rows, list):
            raise ValueError("Invalid column or row structure.")

        for row in rows:
            if not isinstance(row, list):
                raise ValueError("Invalid document row.")

        width = max(
            [len(columns)] + [len(row) for row in rows]
        )

        for index in range(width):

            header = (
                columns[index]
                if index < len(columns)
                else None
            )

            if not is_empty(header):
                continue

            populated_rows = [
                row_number
                for row_number, row in enumerate(rows, start=2)
                if index < len(row)
                and not is_empty(row[index])
            ]

            if not populated_rows:
                continue

            label = column_label(index)

            findings.append({
                "check_type": "UNLABELED_POPULATED_COLUMN",
                "sheet_name": sheet_name,
                "column": label,
                "header_location": f"{sheet_name}!{label}1",
                "content_locations": [
                    f"{sheet_name}!{label}{row_number}"
                    for row_number in populated_rows
                ],
                "rationale": (
                    "A populated column has no identifying header. "
                    "Its information classification remains unresolved."
                ),
            })

    return findings


def evaluate_document_structure(content, configuration):
    results = []

    for check in configuration["checks"]:
        check_type = check["check_type"]

        if check_type != "UNLABELED_POPULATED_COLUMN":
            raise ValueError(
                f"Unsupported deterministic check: {check_type}"
            )

        findings = check_unlabeled_populated_columns(content)

        results.append({
            "check_id": check["check_id"],
            "check_type": check_type,
            "evaluation_method": "DETERMINISTIC",
            "evaluation_state": (
                check["detection_state"]
                if findings else "WHITE"
            ),
            "human_verification_required": (
                check["human_verification_required"]
                if findings else False
            ),
            "findings": findings,
        })

    if not results:
        raise ValueError("No deterministic checks configured.")

    return results
