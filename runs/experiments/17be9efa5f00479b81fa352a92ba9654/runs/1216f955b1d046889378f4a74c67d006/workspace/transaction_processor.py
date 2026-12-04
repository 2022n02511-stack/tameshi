import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted, rejected = [], []
    seen_ids = set()
    originals = {}   # id -> transaction
    refunded = set()  # original ids that have been refunded

    def valid_amount(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 and math.isfinite(x)

    for tx in transactions:
        tx_id = tx.get("id")
        # id must be non‑empty string
        if not isinstance(tx_id, str) or not tx_id or tx_id in seen_ids:
            rejected.append(tx_id)
            continue
        seen_ids.add(tx_id)
        typ = tx.get("type")
        if typ not in {"deposit","withdraw","transfer","refund"}:
            rejected.append(tx_id)
            continue
        try:
            if typ == "deposit":
                acc = tx["account"]
                amt = tx["amount"]
                if acc not in balances or not valid_amount(amt):
                    rejected.append(tx_id)
                    continue
                balances[acc] += amt
                accepted.append(tx_id)
                originals[tx_id] = tx
            elif typ == "withdraw":
                acc = tx["account"]
                amt = tx["amount"]
                if acc not in balances or not valid_amount(amt) or balances[acc] < amt:
                    rejected.append(tx_id)
                    continue
                balances[acc] -= amt
                accepted.append(tx_id)
                originals[tx_id] = tx
            elif typ == "transfer":
                src = tx["from_account"]
                dst = tx["to_account"]
                amt = tx["amount"]
                if src not in balances or dst not in balances or not valid_amount(amt) or balances[src] < amt:
                    rejected.append(tx_id)
                    continue
                balances[src] -= amt
                balances[dst] += amt
                accepted.append(tx_id)
                originals[tx_id] = tx
            else:  # refund
                orig_id = tx["original_transaction_id"]
                orig = originals.get(orig_id)
                if orig is None or orig_id in refunded:
                    rejected.append(tx_id)
                    continue
                if orig["type"] == "refund":
                    rejected.append(tx_id)
                    continue
                # compute reverse
                if orig["type"] == "deposit":
                    acc = orig["account"]
                    amt = orig["amount"]
                    if balances[acc] < amt:
                        rejected.append(tx_id)
                        continue
                    balances[acc] -= amt
                elif orig["type"] == "withdraw":
                    acc = orig["account"]
                    amt = orig["amount"]
                    balances[acc] += amt
                else:  # transfer
                    src = orig["from_account"]
                    dst = orig["to_account"]
                    amt = orig["amount"]
                    if balances[dst] < amt:
                        rejected.append(tx_id)
                        continue
                    balances[dst] -= amt
                    balances[src] += amt
                accepted.append(tx_id)
                refunded.add(orig_id)
        except Exception:
            rejected.append(tx_id)
    return {"balances": balances, "accepted": accepted, "rejected": rejected}
