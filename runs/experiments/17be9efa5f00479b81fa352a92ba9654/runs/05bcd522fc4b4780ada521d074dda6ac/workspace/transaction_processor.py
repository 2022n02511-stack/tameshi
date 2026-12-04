import math

def process_transactions(initial_balances, transactions):
    balances = dict(initial_balances)
    accepted = []
    rejected = []
    processed_ids = set()
    original_transactions = {}
    refunded_ids = set()

    def valid_amount(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0

    for tr in transactions:
        tid = tr.get("id")
        if not isinstance(tid, str) or not tid:
            rejected.append(tid if tid is not None else "")
            continue
        if tid in processed_ids:
            rejected.append(tid)
            continue
        processed_ids.add(tid)

        ttype = tr.get("type")
        if ttype == "deposit":
            acct = tr.get("account")
            amt = tr.get("amount")
            if acct not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            balances[acct] += amt
            accepted.append(tid)
            original_transactions[tid] = tr

        elif ttype == "withdraw":
            acct = tr.get("account")
            amt = tr.get("amount")
            if acct not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            if balances[acct] < amt:
                rejected.append(tid)
                continue
            balances[acct] -= amt
            accepted.append(tid)
            original_transactions[tid] = tr

        elif ttype == "transfer":
            src = tr.get("from_account")
            dst = tr.get("to_account")
            amt = tr.get("amount")
            if src not in balances or dst not in balances or not valid_amount(amt):
                rejected.append(tid)
                continue
            if balances[src] < amt:
                rejected.append(tid)
                continue
            balances[src] -= amt
            balances[dst] += amt
            accepted.append(tid)
            original_transactions[tid] = tr

        elif ttype == "refund":
            orig_id = tr.get("original_transaction_id")
            if orig_id not in original_transactions:
                rejected.append(tid)
                continue
            if orig_id in refunded_ids:
                rejected.append(tid)
                continue
            orig = original_transactions[orig_id]
            otype = orig.get("type")
            if otype == "refund":
                rejected.append(tid)
                continue
            if otype == "deposit":
                acct = orig.get("account")
                amt = orig.get("amount")
                if balances[acct] < amt:
                    rejected.append(tid)
                    continue
                balances[acct] -= amt
            elif otype == "withdraw":
                acct = orig.get("account")
                amt = orig.get("amount")
                balances[acct] += amt
            elif otype == "transfer":
                src = orig.get("from_account")
                dst = orig.get("to_account")
                amt = orig.get("amount")
                if balances[dst] < amt:
                    rejected.append(tid)
                    continue
                balances[src] += amt
                balances[dst] -= amt
            else:
                rejected.append(tid)
                continue
            accepted.append(tid)
            refunded_ids.add(orig_id)

        else:
            rejected.append(tid)

    return {"balances": balances, "accepted": accepted, "rejected": rejected}
