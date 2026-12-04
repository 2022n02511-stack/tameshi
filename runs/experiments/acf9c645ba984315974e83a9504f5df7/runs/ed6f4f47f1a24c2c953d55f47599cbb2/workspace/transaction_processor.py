import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted = []
    rejected = []
    processed_ids = set()
    originals = {}
    refunded = set()
    def valid_amount(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0
    for tx in transactions:
        tx_id = tx.get("id")
        if not isinstance(tx_id, str) or not tx_id:
            rejected.append(tx_id if tx_id is not None else "")
            continue
        if tx_id in processed_ids:
            rejected.append(tx_id)
            continue
        processed_ids.add(tx_id)
        ttype = tx.get("type")
        if ttype == "deposit":
            acct = tx.get("account")
            amt = tx.get("amount")
            if acct not in balances or not valid_amount(amt):
                rejected.append(tx_id)
                continue
            balances[acct] += amt
            accepted.append(tx_id)
            originals[tx_id] = tx
        elif ttype == "withdraw":
            acct = tx.get("account")
            amt = tx.get("amount")
            if acct not in balances or not valid_amount(amt) or balances[acct] < amt:
                rejected.append(tx_id)
                continue
            balances[acct] -= amt
            accepted.append(tx_id)
            originals[tx_id] = tx
        elif ttype == "transfer":
            src = tx.get("from_account")
            dst = tx.get("to_account")
            amt = tx.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt) or balances[src] < amt:
                rejected.append(tx_id)
                continue
            balances[src] -= amt
            balances[dst] += amt
            accepted.append(tx_id)
            originals[tx_id] = tx
        elif ttype == "refund":
            orig_id = tx.get("original_transaction_id")
            if not isinstance(orig_id, str) or not orig_id:
                rejected.append(tx_id)
                continue
            orig = originals.get(orig_id)
            if not orig or orig_id in refunded:
                rejected.append(tx_id)
                continue
            otype = orig.get("type")
            oamt = orig.get("amount")
            if otype == "deposit":
                acct = orig.get("account")
                if balances[acct] < oamt:
                    rejected.append(tx_id)
                    continue
                balances[acct] -= oamt
            elif otype == "withdraw":
                acct = orig.get("account")
                balances[acct] += oamt
            elif otype == "transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                if balances[dst] < oamt:
                    rejected.append(tx_id)
                    continue
                balances[dst] -= oamt
                balances[src] += oamt
            else:
                rejected.append(tx_id)
                continue
            accepted.append(tx_id)
            refunded.add(orig_id)
        else:
            rejected.append(tx_id)
    return {"balances": balances, "accepted": accepted, "rejected": rejected}
