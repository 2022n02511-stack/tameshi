import math

def process_transactions(initial_balances, transactions):
    balances = initial_balances.copy()
    accepted, rejected = [], []
    processed_ids = set()
    accepted_tx = {}
    refunded = set()

    def ok_amount(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0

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
        try:
            if ttype == "deposit":
                acc, amt = tx.get("account"), tx.get("amount")
                if acc not in balances or not ok_amount(amt):
                    raise ValueError
                balances[acc] += amt
                accepted.append(tx_id)
                accepted_tx[tx_id] = tx
            elif ttype == "withdraw":
                acc, amt = tx.get("account"), tx.get("amount")
                if acc not in balances or not ok_amount(amt) or balances[acc] < amt:
                    raise ValueError
                balances[acc] -= amt
                accepted.append(tx_id)
                accepted_tx[tx_id] = tx
            elif ttype == "transfer":
                src, dst, amt = tx.get("from_account"), tx.get("to_account"), tx.get("amount")
                if src not in balances or dst not in balances or not ok_amount(amt) or balances[src] < amt:
                    raise ValueError
                balances[src] -= amt
                balances[dst] += amt
                accepted.append(tx_id)
                accepted_tx[tx_id] = tx
            elif ttype == "refund":
                orig_id = tx.get("original_transaction_id")
                if orig_id not in accepted_tx or orig_id in refunded:
                    rejected.append(tx_id)
                    continue
                orig = accepted_tx[orig_id]
                if orig.get("type") == "refund":
                    rejected.append(tx_id)
                    continue
                sim = balances.copy()
                otype, oamt = orig.get("type"), orig.get("amount")
                if otype == "deposit":
                    acc = orig["account"]
                    sim[acc] -= oamt
                elif otype == "withdraw":
                    acc = orig["account"]
                    sim[acc] += oamt
                elif otype == "transfer":
                    src, dst = orig["from_account"], orig["to_account"]
                    sim[src] += oamt
                    sim[dst] -= oamt
                if any(v < 0 for v in sim.values()):
                    rejected.append(tx_id)
                    continue
                balances = sim
                accepted.append(tx_id)
                refunded.add(orig_id)
            else:
                raise ValueError
        except Exception:
            rejected.append(tx_id)
    return {"balances": balances, "accepted": accepted, "rejected": rejected}
