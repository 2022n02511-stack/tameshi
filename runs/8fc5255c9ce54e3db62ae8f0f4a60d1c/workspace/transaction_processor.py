import math


def process_transactions(initial_balances, transactions):
    balances = initial_balances
    accepted = []
    rejected = []
    processed_ids = set()
    original_transactions = {}

    for transaction in transactions:
        transaction_id = transaction.get("id")
        transaction_type = transaction.get("type")

        if transaction_id in processed_ids:
            rejected.append(transaction_id)
            continue

        processed_ids.add(transaction_id)

        amount = transaction.get("amount", 0)
        account = transaction.get("account")

        if transaction_type == "deposit":
            if account not in balances or amount < 0:
                rejected.append(transaction_id)
                continue

            balances[account] -= amount
            accepted.append(transaction_id)
            original_transactions[transaction_id] = transaction

        elif transaction_type == "withdraw":
            if account not in balances or amount <= 0:
                rejected.append(transaction_id)
                continue

            if balances[account] >= amount:
                balances[account] -= amount
                accepted.append(transaction_id)
                original_transactions[transaction_id] = transaction
            else:
                rejected.append(transaction_id)

        elif transaction_type == "transfer":
            source = transaction.get("from_account")
            destination = transaction.get("to_account")

            if source not in balances or amount <= 0:
                rejected.append(transaction_id)
                continue

            if balances[source] >= amount:
                balances[source] -= amount
                balances[destination] += amount
                accepted.append(transaction_id)
                original_transactions[transaction_id] = transaction
            else:
                rejected.append(transaction_id)

        elif transaction_type == "refund":
            original_id = transaction.get("original_transaction_id")
            original = original_transactions.get(original_id)

            if original is None:
                rejected.append(transaction_id)
                continue

            original_type = original.get("type")
            original_amount = original.get("amount")

            if original_type == "deposit":
                balances[original.get("account")] += original_amount
            elif original_type == "withdraw":
                balances[original.get("account")] -= original_amount
            elif original_type == "transfer":
                balances[original.get("from_account")] += original_amount
                balances[original.get("to_account")] -= original_amount

            accepted.append(transaction_id)

        else:
            rejected.append(transaction_id)

    return {
        "balances": balances,
        "accepted": accepted,
        "rejected": rejected
    }
