import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted = []
    rejected = []
    processed_ids = set()
    originals = {}
    refunded = set()

    def valid_amount(a):
        return isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a) and a > 0

    for tx in transactions:
        tx_id = tx.get("id")
        if not isinstance(tx_id, str) or not tx_id:
            rejected.append(tx_id)
            continue
        if tx_id in processed_ids:
            rejected.append(tx_id)
            continue
        processed_ids.add(tx_id)
        ttype = tx.get("type")
        if ttype == "deposit":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not valid_amount(amt):
                rejected.append(tx_id)
                continue
            balances[acc] += amt
            accepted.append(tx_id)
            originals[tx_id] = tx
        elif ttype == "withdraw":
            acc = tx.get("account")
            amt = tx.get("amount")
            if acc not in balances or not valid_amount(amt):
                rejected.append(tx_id)
                continue
            if balances[acc] >= amt:
                balances[acc] -= amt
                accepted.append(tx_id)
                originals[tx_id] = tx
            else:
                rejected.append(tx_id)
        elif ttype == "transfer":
            src = tx.get("from_account")
            dst = tx.get("to_account")
            amt = tx.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt):
                rejected.append(tx_id)
                continue
            if balances[src] >= amt:
                balances[src] -= amt
                balances[dst] += amt
                accepted.append(tx_id)
                originals[tx_id] = tx
            else:
                rejected.append(tx_id)
        elif ttype == "refund":
            orig_id = tx.get("original_transaction_id")
            if orig_id not in originals or orig_id in refunded:
                rejected.append(tx_id)
                continue
            orig = originals[orig_id]
            if orig.get("type") == "refund":
                rejected.append(tx_id)
                continue
            amt = orig.get("amount")
            if not valid_amount(amt):
                rejected.append(tx_id)
                continue
            # Determine reversal effect
            if orig.get("type") == "deposit":
                acc = orig.get("account")
                if balances[acc] < amt:
                    rejected.append(tx_id)
                    continue
                balances[acc] -= amt
            elif orig.get("type") == "withdraw":
                acc = orig.get("account")
                balances[acc] += amt
            elif orig.get("type") == "transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                if balances[dst] < amt:
                    rejected.append(tx_id)
                    continue
                balances[dst] -= amt
                balances[src] += amt
            else:
                rejected.append(tx_id)
                continue
            accepted.append(tx_id)
            refunded.add(orig_id)
        else:
            rejected.append(tx_id)
    return {"balances": balances, "accepted": accepted, "rejected": rejected}
